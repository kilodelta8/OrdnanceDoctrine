/*==========================================
 * @author: John S. Durham
 * @date: 12/09/2026
 * @file: knowledge_handler.cpp
 * @description: C++20 implementation of OrdnanceBus KnowledgeHandler: POSIX loopback HTTP/1.1 client for kiwix-serve search & OPDS catalog, atomic mkstemp+fsync+rename Nginx config writer for EMCON-SILENT & Red-Light Night Vision, and JSON-RPC dispatcher.
 * @andMore: License: GPL-3.0; Dependencies: C++20 STL, POSIX sockets/unistd; Target: arm64/x86_64/macOS; Security: Refuses non-loopback Kiwix hosts and uses atomic rename to prevent truncated Nginx fragments on power loss.
 *==========================================*/
#include "ordnance/knowledge_handler.hpp"

#include <arpa/inet.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <unistd.h>

#include <algorithm>
#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iomanip>
#include <regex>
#include <sstream>

namespace ordnance::bus {

namespace {

bool default_reload_nginx() {
    // Only reload if nginx config validates cleanly
    const int rc = std::system("nginx -t >/dev/null 2>&1 && (systemctl reload nginx.service >/dev/null 2>&1 || nginx -s reload >/dev/null 2>&1)");
    return rc == 0;
}

std::string strip_html_tags(const std::string& s) {
    static const std::regex tag_re("<[^>]*>");
    std::string out = std::regex_replace(s, tag_re, "");
    static const std::regex ws_re("[ \\t\\r\\n]+");
    out = std::regex_replace(out, ws_re, " ");
    const auto first = out.find_first_not_of(' ');
    if (first == std::string::npos) {
        return "";
    }
    const auto last = out.find_last_not_of(' ');
    return out.substr(first, last - first + 1);
}

std::string extract_json_string(const std::string& json, const std::string& key) {
    const std::regex re("\"" + key + "\"\\s*:\\s*\"((?:[^\"\\\\]|\\\\.)*)\"");
    std::smatch m;
    if (std::regex_search(json, m, re)) {
        return m[1].str();
    }
    return "";
}

bool extract_json_int(const std::string& json, const std::string& key, int& out_val) {
    const std::regex re("\"" + key + "\"\\s*:\\s*([0-9]+)");
    std::smatch m;
    if (std::regex_search(json, m, re)) {
        out_val = std::stoi(m[1].str());
        return true;
    }
    return false;
}

bool extract_json_bool(const std::string& json, const std::string& key, bool& out_val) {
    const std::regex re("\"" + key + "\"\\s*:\\s*(true|false)");
    std::smatch m;
    if (std::regex_search(json, m, re)) {
        out_val = (m[1].str() == "true");
        return true;
    }
    return false;
}

std::string extract_xml_tag(const std::string& block, const std::string& tag) {
    const std::regex re("<" + tag + "(?:\\s[^>]*)?>([\\s\\S]*?)</" + tag + ">", std::regex::icase);
    std::smatch m;
    if (std::regex_search(block, m, re)) {
        return strip_html_tags(m[1].str());
    }
    return "";
}

}  // namespace

KnowledgeHandler::KnowledgeHandler(KnowledgeHandlerConfig config, NginxReloader reloader)
    : cfg_(std::move(config)),
      reloader_(reloader ? std::move(reloader) : default_reload_nginx) {}

std::string KnowledgeHandler::json_escape(const std::string& input) {
    std::ostringstream oss;
    for (unsigned char c : input) {
        switch (c) {
            case '"': oss << "\\\""; break;
            case '\\': oss << "\\\\"; break;
            case '\b': oss << "\\b"; break;
            case '\f': oss << "\\f"; break;
            case '\n': oss << "\\n"; break;
            case '\r': oss << "\\r"; break;
            case '\t': oss << "\\t"; break;
            default:
                if (c < 0x20) {
                    oss << "\\u" << std::hex << std::setw(4) << std::setfill('0') << static_cast<int>(c);
                } else {
                    oss << static_cast<char>(c);
                }
        }
    }
    return oss.str();
}

std::string KnowledgeHandler::url_encode(const std::string& input) {
    std::ostringstream oss;
    for (unsigned char c : input) {
        if (std::isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') {
            oss << static_cast<char>(c);
        } else if (c == ' ') {
            oss << "%20";
        } else {
            oss << '%' << std::uppercase << std::hex << std::setw(2) << std::setfill('0') << static_cast<int>(c);
        }
    }
    return oss.str();
}

bool KnowledgeHandler::write_file_atomic(const std::filesystem::path& target, const std::string& content) const {
    std::error_code ec;
    std::filesystem::create_directories(target.parent_path(), ec);
    if (ec) {
        return false;
    }

    std::string tmpl = (target.parent_path() / (target.filename().string() + ".tmp.XXXXXX")).string();
    std::vector<char> buf(tmpl.begin(), tmpl.end());
    buf.push_back('\0');

    const int fd = ::mkstemp(buf.data());
    if (fd < 0) {
        return false;
    }

    const char* ptr = content.data();
    std::size_t remaining = content.size();
    while (remaining > 0) {
        const ssize_t written = ::write(fd, ptr, remaining);
        if (written < 0) {
            ::close(fd);
            ::unlink(buf.data());
            return false;
        }
        ptr += written;
        remaining -= static_cast<std::size_t>(written);
    }

    ::fchmod(fd, 0644);
    ::fsync(fd);
    ::close(fd);

    if (::rename(buf.data(), target.c_str()) != 0) {
        ::unlink(buf.data());
        return false;
    }
    return true;
}

bool KnowledgeHandler::reload_nginx() const {
    if (!cfg_.reload_nginx_on_change) {
        return true;
    }
    return reloader_ ? reloader_() : true;
}

bool KnowledgeHandler::on_emcon_changed(EmconState state) {
    std::string conf;
    if (state == EmconState::Silent) {
        // Block LAN (10.88.0.1:80) under EMCON-SILENT while preserving loopback access
        conf = "# Managed by ordnanced (OrdnanceBus) — EMCON-SILENT ACTIVE\n"
               "allow 127.0.0.1;\n"
               "allow ::1;\n"
               "deny all;\n";
    } else {
        conf = "# Managed by ordnanced (OrdnanceBus) — EMCON-NORMAL\n"
               "allow all;\n";
    }
    if (!write_file_atomic(cfg_.emcon_conf_path, conf)) {
        return false;
    }
    return reload_nginx();
}

bool KnowledgeHandler::on_redlight_changed(bool enabled) {
    std::string conf;
    if (enabled) {
        conf = "# Managed by ordnanced (OrdnanceBus) — RED-LIGHT NIGHT VISION ACTIVE\n"
               "sub_filter_once off;\n"
               "sub_filter_types text/html;\n"
               "sub_filter '<html' '<html data-theme=\"red\"';\n"
               "sub_filter '</head>' '<link rel=\"stylesheet\" href=\"/_ordnance/redlight.css\"></head>';\n";
    } else {
        conf = "# Managed by ordnanced (OrdnanceBus) — TACTICAL DARK DEFAULT\n";
    }
    if (!write_file_atomic(cfg_.theme_conf_path, conf)) {
        return false;
    }
    return reload_nginx();
}

bool KnowledgeHandler::http_get_loopback(
    const std::string& path_and_query,
    std::string& out_body,
    std::string& out_err) const {
    // Hard constraint: never allow non-loopback Kiwix queries
    if (cfg_.kiwix_host != "127.0.0.1" && cfg_.kiwix_host != "::1") {
        out_err = "Refusing non-loopback kiwix_host: " + cfg_.kiwix_host;
        return false;
    }

    const int sock = ::socket(AF_INET, SOCK_STREAM, 0);
    if (sock < 0) {
        out_err = "socket() failed";
        return false;
    }

    struct timeval tv {};
    tv.tv_sec = cfg_.http_timeout_ms / 1000;
    tv.tv_usec = (cfg_.http_timeout_ms % 1000) * 1000;
    ::setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
    ::setsockopt(sock, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv));

    sockaddr_in addr {};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(cfg_.kiwix_port);
    ::inet_pton(AF_INET, "127.0.0.1", &addr.sin_addr);

    if (::connect(sock, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) != 0) {
        ::close(sock);
        out_err = "connect(127.0.0.1:" + std::to_string(cfg_.kiwix_port) + ") failed";
        return false;
    }

    std::ostringstream req;
    req << "GET " << path_and_query << " HTTP/1.1\r\n"
        << "Host: 127.0.0.1:" << cfg_.kiwix_port << "\r\n"
        << "Accept-Encoding: identity\r\n"
        << "Connection: close\r\n\r\n";
    const std::string req_str = req.str();
    if (::send(sock, req_str.data(), req_str.size(), 0) < 0) {
        ::close(sock);
        out_err = "send() failed";
        return false;
    }

    std::string raw;
    char buf[4096];
    for (;;) {
        const ssize_t n = ::recv(sock, buf, sizeof(buf), 0);
        if (n <= 0) {
            break;
        }
        raw.append(buf, static_cast<std::size_t>(n));
    }
    ::close(sock);

    const auto hdr_end = raw.find("\r\n\r\n");
    if (hdr_end == std::string::npos) {
        out_err = "Malformed HTTP response from kiwix-serve";
        return false;
    }
    out_body = raw.substr(hdr_end + 4);
    return true;
}

std::vector<SearchHit> KnowledgeHandler::parse_kiwix_search_html(const std::string& html, std::size_t limit) {
    std::vector<SearchHit> hits;
    // Matches standard kiwix-serve search result <li> items containing <a href="...">Title</a> and <cite>/snippet
    static const std::regex li_re("<li[^>]*>([\\s\\S]*?)</li>", std::regex::icase);
    static const std::regex a_re("<a[^>]*href=[\"']([^\"']+)[\"'][^>]*>([\\s\\S]*?)</a>", std::regex::icase);
    static const std::regex cite_re("<cite[^>]*>([\\s\\S]*?)</cite>", std::regex::icase);

    auto begin = std::sregex_iterator(html.begin(), html.end(), li_re);
    auto end = std::sregex_iterator();
    for (auto it = begin; it != end && hits.size() < limit; ++it) {
        const std::string li_body = (*it)[1].str();
        std::smatch am;
        if (!std::regex_search(li_body, am, a_re)) {
            continue;
        }
        const std::string href = am[1].str();
        const std::string title = strip_html_tags(am[2].str());
        if (href.empty() || title.empty() || href.find("/search?") == 0) {
            continue;
        }

        std::string snippet;
        std::smatch cm;
        if (std::regex_search(li_body, cm, cite_re)) {
            snippet = strip_html_tags(cm[1].str());
        } else {
            snippet = strip_html_tags(li_body);
        }

        // Extract ZIM book prefix from /content/<book>/... or /<book>/...
        std::string book;
        static const std::regex book_re("^/(?:content/)?([^/]+)/");
        std::smatch bm;
        if (std::regex_search(href, bm, book_re)) {
            book = bm[1].str();
        }

        hits.push_back(SearchHit{title, href, book, snippet});
    }
    return hits;
}

std::vector<CatalogEntry> KnowledgeHandler::parse_opds_entries_xml(const std::string& xml) {
    std::vector<CatalogEntry> entries;
    static const std::regex entry_re("<entry[^>]*>([\\s\\S]*?)</entry>", std::regex::icase);
    auto begin = std::sregex_iterator(xml.begin(), xml.end(), entry_re);
    auto end = std::sregex_iterator();
    for (auto it = begin; it != end; ++it) {
        const std::string block = (*it)[1].str();
        entries.push_back(CatalogEntry{
            extract_xml_tag(block, "id"),
            extract_xml_tag(block, "title"),
            extract_xml_tag(block, "name"),
            extract_xml_tag(block, "language"),
            extract_xml_tag(block, "summary"),
        });
    }
    return entries;
}

std::vector<CatalogEntry> KnowledgeHandler::list_catalog() const {
    std::string body, err;
    if (!http_get_loopback("/catalog/v2/entries?count=-1", body, err)) {
        return {};
    }
    return parse_opds_entries_xml(body);
}

std::string KnowledgeHandler::search_json(const std::string& query, std::size_t limit) const {
    const std::size_t safe_limit = std::clamp<std::size_t>(limit, 1, 100);
    std::string body, err;
    const std::string path =
        "/search?pattern=" + url_encode(query) + "&pageLength=" + std::to_string(safe_limit);

    if (!http_get_loopback(path, body, err)) {
        return "{\"ok\":false,\"error\":\"" + json_escape(err) + "\",\"query\":\"" +
               json_escape(query) + "\",\"results\":[]}";
    }

    const auto hits = parse_kiwix_search_html(body, safe_limit);
    const auto catalog = list_catalog();

    std::ostringstream oss;
    oss << "{\"ok\":true,\"query\":\"" << json_escape(query) << "\","
        << "\"limit\":" << safe_limit << ","
        << "\"total_returned\":" << hits.size() << ","
        << "\"catalog_books\":" << catalog.size() << ","
        << "\"results\":[";
    for (std::size_t i = 0; i < hits.size(); ++i) {
        if (i > 0) oss << ',';
        oss << "{\"title\":\"" << json_escape(hits[i].title) << "\","
            << "\"url\":\"http://127.0.0.1:" << cfg_.kiwix_port << json_escape(hits[i].url) << "\","
            << "\"path\":\"" << json_escape(hits[i].url) << "\","
            << "\"book\":\"" << json_escape(hits[i].book) << "\","
            << "\"snippet\":\"" << json_escape(hits[i].snippet) << "\"}";
    }
    oss << "]}";
    return oss.str();
}

std::string KnowledgeHandler::dispatch_ipc(const std::string& request_json) {
    const std::string method = extract_json_string(request_json, "method");
    if (method == "knowledge.search") {
        const std::string query = extract_json_string(request_json, "query");
        int limit = 10;
        extract_json_int(request_json, "limit", limit);
        if (query.empty()) {
            return "{\"ok\":false,\"error\":\"missing query parameter\",\"results\":[]}";
        }
        return search_json(query, static_cast<std::size_t>(std::max(1, limit)));
    }
    if (method == "knowledge.catalog") {
        const auto entries = list_catalog();
        std::ostringstream oss;
        oss << "{\"ok\":true,\"entries\":[";
        for (std::size_t i = 0; i < entries.size(); ++i) {
            if (i > 0) oss << ',';
            oss << "{\"id\":\"" << json_escape(entries[i].id) << "\","
                << "\"title\":\"" << json_escape(entries[i].title) << "\","
                << "\"name\":\"" << json_escape(entries[i].name) << "\","
                << "\"language\":\"" << json_escape(entries[i].language) << "\","
                << "\"summary\":\"" << json_escape(entries[i].summary) << "\"}";
        }
        oss << "]}";
        return oss.str();
    }
    if (method == "emcon.set") {
        const std::string mode = extract_json_string(request_json, "mode");
        const EmconState state = (mode == "EMCON-SILENT" || mode == "silent")
            ? EmconState::Silent
            : EmconState::Normal;
        const bool ok = on_emcon_changed(state);
        return std::string("{\"ok\":") + (ok ? "true" : "false") +
               ",\"mode\":\"" + (state == EmconState::Silent ? "EMCON-SILENT" : "EMCON-NORMAL") + "\"}";
    }
    if (method == "theme.redlight.set") {
        bool enabled = false;
        extract_json_bool(request_json, "enabled", enabled);
        const bool ok = on_redlight_changed(enabled);
        return std::string("{\"ok\":") + (ok ? "true" : "false") +
               ",\"redlight\":" + (enabled ? "true" : "false") + "}";
    }
    return "{\"ok\":false,\"error\":\"unknown method: " + json_escape(method) + "\"}";
}

}  // namespace ordnance::bus
