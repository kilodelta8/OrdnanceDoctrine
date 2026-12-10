/*==========================================
 * @author: John S. Durham
 * @date: 12/09/2026
 * @file: test_knowledge_handler.cpp
 * @description: Standalone C++20 unit test verifying KnowledgeHandler atomic EMCON-SILENT / EMCON-NORMAL rewrites, Red-Light Night Vision sub_filter fragment generation, Kiwix search HTML parsing, and OPDS v2 catalog XML parsing.
 * @andMore: License: GPL-3.0; Dependencies: ordnance_knowledge_bus static library; Target: arm64/x86_64/macOS; Executed via CTest and CI workflows.
 *==========================================*/
#include "ordnance/knowledge_handler.hpp"

#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>

using ordnance::bus::EmconState;
using ordnance::bus::KnowledgeHandler;
using ordnance::bus::KnowledgeHandlerConfig;

static std::string read_all(const std::filesystem::path& p) {
    std::ifstream ifs(p);
    std::ostringstream oss;
    oss << ifs.rdbuf();
    return oss.str();
}

int main() {
    namespace fs = std::filesystem;
    const fs::path tmp = fs::temp_directory_path() / "ordnanced_knowledge_test";
    fs::remove_all(tmp);
    fs::create_directories(tmp);

    int reload_count = 0;
    KnowledgeHandlerConfig cfg;
    cfg.run_dir = tmp;
    cfg.emcon_conf_path = tmp / "emcon-wiki.conf";
    cfg.theme_conf_path = tmp / "theme-wiki.conf";
    cfg.reload_nginx_on_change = true;

    KnowledgeHandler handler(cfg, [&reload_count]() {
        ++reload_count;
        return true;
    });

    // 1. Test EMCON-SILENT transition blocks LAN while preserving loopback
    assert(handler.on_emcon_changed(EmconState::Silent));
    assert(reload_count == 1);
    const std::string emcon_silent = read_all(cfg.emcon_conf_path);
    assert(emcon_silent.find("deny all;") != std::string::npos);
    assert(emcon_silent.find("allow 127.0.0.1;") != std::string::npos);

    // 2. Test EMCON-NORMAL transition restores LAN access
    const std::string normal_resp = handler.dispatch_ipc(R"({"method":"emcon.set","mode":"EMCON-NORMAL"})");
    assert(normal_resp.find("\"ok\":true") != std::string::npos);
    assert(reload_count == 2);
    const std::string emcon_normal = read_all(cfg.emcon_conf_path);
    assert(emcon_normal.find("allow all;") != std::string::npos);

    // 3. Test Red-Light Night Vision sub_filter injection across all ZIMs
    const std::string red_resp = handler.dispatch_ipc(R"({"method":"theme.redlight.set","enabled":true})");
    assert(red_resp.find("\"redlight\":true") != std::string::npos);
    assert(reload_count == 3);
    const std::string red_conf = read_all(cfg.theme_conf_path);
    assert(red_conf.find("sub_filter '<html' '<html data-theme=\"red\"';") != std::string::npos);
    assert(red_conf.find("/_ordnance/redlight.css") != std::string::npos);

    // 4. Test Kiwix search HTML parser
    const std::string sample_html =
        "<ul>"
        "<li><a href=\"/content/ordnance-doctrine-core/ics-forms.html\">ICS 205 Radio Plan</a>"
        "<cite>Fillable ICS 205 Incident Radio Communications Plan</cite></li>"
        "<li><a href=\"/content/ordnance-doctrine-core/manuals/auxcomm-fog-checklist.html\">AUXCOMM FOG</a>"
        "<cite>COML integration and ICS 205 net control</cite></li>"
        "</ul>";
    const auto hits = KnowledgeHandler::parse_kiwix_search_html(sample_html, 5);
    assert(hits.size() == 2);
    assert(hits[0].title == "ICS 205 Radio Plan");
    assert(hits[0].book == "ordnance-doctrine-core");

    // 5. Test OPDS v2 XML catalog parser
    const std::string sample_opds =
        "<feed><entry><id>urn:uuid:1</id><title>OrdnanceOS Doctrine</title>"
        "<name>ordnance-doctrine-core</name><language>eng</language>"
        "<summary>Offline doctrine archive</summary></entry></feed>";
    const auto entries = KnowledgeHandler::parse_opds_entries_xml(sample_opds);
    assert(entries.size() == 1);
    assert(entries[0].name == "ordnance-doctrine-core");

    fs::remove_all(tmp);
    std::cout << "[test_knowledge_handler] ALL C++20 ASSERTIONS PASSED\n";
    return 0;
}
