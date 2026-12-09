#pragma once

#include <cstdint>
#include <filesystem>
#include <functional>
#include <string>
#include <vector>

namespace ordnance::bus {

enum class EmconState {
    Normal,
    Silent,
};

struct SearchHit {
    std::string title;
    std::string url;
    std::string book;
    std::string snippet;
};

struct CatalogEntry {
    std::string id;
    std::string title;
    std::string name;
    std::string language;
    std::string summary;
};

struct KnowledgeHandlerConfig {
    std::string kiwix_host = "127.0.0.1";
    std::uint16_t kiwix_port = 8088;
    std::filesystem::path run_dir = "/run/ordnance";
    std::filesystem::path emcon_conf_path = "/run/ordnance/emcon-wiki.conf";
    std::filesystem::path theme_conf_path = "/run/ordnance/theme-wiki.conf";
    bool reload_nginx_on_change = true;
    int http_timeout_ms = 3000;
};

/**
 * OrdnanceBus (ordnanced) Knowledge Base IPC & State Handler.
 *
 * Responsibilities:
 *  - Handles `knowledge.search(query, limit)` by querying local 127.0.0.1:8088/search
 *    and OPDS `/catalog/v2/entries` and returning structured JSON results.
 *  - Hooks EMCON-SILENT transitions to atomically rewrite `/run/ordnance/emcon-wiki.conf`
 *    (blocking LAN 10.88.0.1:80 while keeping 127.0.0.1:8088 live) and reload Nginx.
 *  - Hooks Red-Light Night Vision mode to atomically rewrite `/run/ordnance/theme-wiki.conf`
 *    with `sub_filter` rules injecting `<html data-theme="red"` and `/_ordnance/redlight.css`
 *    across all ZIMs (including stock Wikipedia/WikiMed), and reload Nginx.
 */
class KnowledgeHandler {
public:
    using NginxReloader = std::function<bool()>;

    explicit KnowledgeHandler(
        KnowledgeHandlerConfig config = {},
        NginxReloader reloader = nullptr);

    // Core IPC method: knowledge.search(query, limit) -> structured JSON string
    std::string search_json(const std::string& query, std::size_t limit = 10) const;

    // Query Kiwix OPDS v2 catalog at /catalog/v2/entries
    std::vector<CatalogEntry> list_catalog() const;

    // State transition hooks called by OrdnanceBus EMCON / Night-Vision controllers
    bool on_emcon_changed(EmconState state);
    bool on_redlight_changed(bool enabled);

    // Unified IPC JSON dispatcher (suitable for ZeroMQ ROUTER/REP socket loop)
    // Supported methods: "knowledge.search", "knowledge.catalog", "emcon.set", "theme.redlight.set"
    std::string dispatch_ipc(const std::string& request_json);

    // Pure helpers exposed for deterministic unit testing
    static std::vector<SearchHit> parse_kiwix_search_html(const std::string& html, std::size_t limit);
    static std::vector<CatalogEntry> parse_opds_entries_xml(const std::string& xml);
    static std::string json_escape(const std::string& input);
    static std::string url_encode(const std::string& input);

private:
    KnowledgeHandlerConfig cfg_;
    NginxReloader reloader_;

    bool write_file_atomic(const std::filesystem::path& target, const std::string& content) const;
    bool reload_nginx() const;
    bool http_get_loopback(const std::string& path_and_query, std::string& out_body, std::string& out_err) const;
};

}  // namespace ordnance::bus
