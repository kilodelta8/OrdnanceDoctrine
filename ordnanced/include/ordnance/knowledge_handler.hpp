/*==========================================
 * @author: John S. Durham
 * @date: 12/09/2026
 * @file: knowledge_handler.hpp
 * @description: C++20 OrdnanceBus (ordnanced) IPC handler interface for local loopback Kiwix search, OPDS v2 catalog queries, and atomic Nginx EMCON-SILENT / Red-Light Night Vision configuration updates.
 * @andMore: License: GPL-3.0; Dependencies: C++20 STL, POSIX sockets/filesystem; Target: arm64 (RPi 5) / x86_64 (Ubuntu) / macOS; Security: Strictly restricts Kiwix HTTP queries to loopback (127.0.0.1 / ::1).
 *==========================================*/
#pragma once

#include <cstdint>
#include <filesystem>
#include <functional>
#include <string>
#include <vector>

namespace ordnance::bus {

/** @brief Operational Emissions Control (EMCON) posture governing LAN reverse-proxy access. */
enum class EmconState {
    Normal,  /**< Standard tactical LAN access allowed on 10.88.0.1:80. */
    Silent,  /**< LAN blocked via Nginx deny all; loopback 127.0.0.1:8088 stays live. */
};

/** @brief Structured search result parsed from local kiwix-serve HTML search output. */
struct SearchHit {
    std::string title;    /**< Document or article title. */
    std::string url;      /**< Relative Kiwix content path. */
    std::string book;     /**< Source ZIM identifier extracted from URL path. */
    std::string snippet;  /**< Plain-text excerpt matching the query. */
};

/** @brief ZIM book metadata parsed from kiwix-serve OPDS v2 /catalog/v2/entries XML. */
struct CatalogEntry {
    std::string id;        /**< OPDS URN/UUID identifier. */
    std::string title;     /**< Human-readable ZIM title. */
    std::string name;      /**< Short book slug. */
    std::string language;  /**< ISO-639 language code. */
    std::string summary;   /**< Short archive summary. */
};

/** @brief Runtime configuration for KnowledgeHandler loopback client and tmpfs Nginx fragments. */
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
 * @class KnowledgeHandler
 * @brief OrdnanceBus (ordnanced) Knowledge Base IPC & EMCON/Red-Light State Controller.
 *
 * @details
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

    /**
     * @brief Construct a KnowledgeHandler with optional custom config and Nginx reload callback.
     * @param config Loopback Kiwix endpoint and tmpfs Nginx config paths.
     * @param reloader Optional reload hook (defaults to `nginx -t` + `systemctl reload nginx`).
     */
    explicit KnowledgeHandler(
        KnowledgeHandlerConfig config = {},
        NginxReloader reloader = nullptr);

    /**
     * @brief Execute `knowledge.search(query, limit)` against loopback kiwix-serve.
     * @param query Plain-text full-text search query (e.g., "ICS 205", "MGRS").
     * @param limit Maximum number of search hits to return (clamped to 1..100).
     * @return Structured JSON response string with ok flag, hits, and catalog book count.
     */
    std::string search_json(const std::string& query, std::size_t limit = 10) const;

    /**
     * @brief Query Kiwix OPDS v2 catalog at `/catalog/v2/entries`.
     * @return Vector of mounted ZIM catalog entries.
     */
    std::vector<CatalogEntry> list_catalog() const;

    /**
     * @brief Atomically update `/run/ordnance/emcon-wiki.conf` on EMCON state transition.
     * @param state New EmconState (`Normal` or `Silent`).
     * @return true if atomic file swap and Nginx reload succeeded.
     */
    bool on_emcon_changed(EmconState state);

    /**
     * @brief Atomically update `/run/ordnance/theme-wiki.conf` for Red-Light Night Vision mode.
     * @param enabled true to inject Red-Light CSS across all ZIMs; false for default dark mode.
     * @return true if atomic file swap and Nginx reload succeeded.
     */
    bool on_redlight_changed(bool enabled);

    /**
     * @brief Unified OrdnanceBus JSON-RPC dispatcher (`knowledge.search`, `knowledge.catalog`, `emcon.set`, `theme.redlight.set`).
     * @param request_json Raw JSON request payload received over ZeroMQ/IPC.
     * @return JSON response payload.
     */
    std::string dispatch_ipc(const std::string& request_json);

    /** @brief Parse kiwix-serve `/search` HTML into structured SearchHit records. */
    static std::vector<SearchHit> parse_kiwix_search_html(const std::string& html, std::size_t limit);
    /** @brief Parse kiwix-serve `/catalog/v2/entries` Atom/OPDS XML into CatalogEntry records. */
    static std::vector<CatalogEntry> parse_opds_entries_xml(const std::string& xml);
    /** @brief RFC 8259 JSON string escaper. */
    static std::string json_escape(const std::string& input);
    /** @brief RFC 3986 percent-encoder for query parameters. */
    static std::string url_encode(const std::string& input);

private:
    KnowledgeHandlerConfig cfg_;
    NginxReloader reloader_;

    bool write_file_atomic(const std::filesystem::path& target, const std::string& content) const;
    bool reload_nginx() const;
    bool http_get_loopback(const std::string& path_and_query, std::string& out_body, std::string& out_err) const;
};

}  // namespace ordnance::bus
