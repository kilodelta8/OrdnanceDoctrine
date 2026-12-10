<!--==========================================
  @author: John S. Durham
  @date: 12/09/2026
  @file: mgrs-grid.svg.inc
  @description: Inline HTML5 SVG tactical diagram illustrating MGRS grid coordinate plotting (Read RIGHT then UP, 4/6/8-digit precision, and LARS declination mnemonic).
  @andMore: License: GPL-3.0 / Public Domain doctrine; Target: Air-gapped Tier-0 Kiwix ZIM (zero external xmlns URLs; Red-Light Night Vision filter compatible).
==========================================-->
<svg viewBox="0 0 640 240" role="img" aria-label="MGRS Right and Up Grid Coordinate Plotting Diagram">
  <rect x="0" y="0" width="640" height="240" fill="#0d1114"/>
  <rect x="70" y="25" width="180" height="165" fill="#151c22" stroke="#3e5060" stroke-width="2"/>
  <line x1="130" y1="25" x2="130" y2="190" stroke="#2a3742" stroke-width="1"/>
  <line x1="190" y1="25" x2="190" y2="190" stroke="#2a3742" stroke-width="1"/>
  <line x1="70" y1="80" x2="250" y2="80" stroke="#2a3742" stroke-width="1"/>
  <line x1="70" y1="135" x2="250" y2="135" stroke="#2a3742" stroke-width="1"/>
  <line x1="70" y1="190" x2="178" y2="190" stroke="#d9822b" stroke-width="3"/>
  <line x1="178" y1="190" x2="178" y2="96" stroke="#f0a44b" stroke-width="3"/>
  <circle cx="178" cy="96" r="6" fill="#f0a44b" stroke="#0d1114" stroke-width="2"/>
  <text x="70" y="210" fill="#9fb0bf" font-family="monospace" font-size="12" text-anchor="middle">23</text>
  <text x="190" y="210" fill="#9fb0bf" font-family="monospace" font-size="12" text-anchor="middle">24</text>
  <text x="52" y="194" fill="#9fb0bf" font-family="monospace" font-size="12" text-anchor="end">06</text>
  <text x="52" y="84" fill="#9fb0bf" font-family="monospace" font-size="12" text-anchor="end">07</text>
  <text x="126" y="226" fill="#d9822b" font-family="sans-serif" font-size="11" font-weight="bold" text-anchor="middle">1. READ RIGHT (Easting)</text>
  <text x="208" y="148" fill="#f0a44b" font-family="sans-serif" font-size="11" font-weight="bold">2. UP</text>
  <rect x="290" y="25" width="325" height="185" rx="6" fill="#151c22" stroke="#3e5060" stroke-width="1.5"/>
  <text x="310" y="52" fill="#f0a44b" font-family="monospace" font-size="16" font-weight="bold">18S UJ 2348 0648</text>
  <text x="310" y="78" fill="#e4ebf1" font-family="sans-serif" font-size="12">18S  = Grid Zone Designator (GZD)</text>
  <text x="310" y="100" fill="#e4ebf1" font-family="sans-serif" font-size="12">UJ   = 100,000-meter Square ID</text>
  <text x="310" y="122" fill="#e4ebf1" font-family="sans-serif" font-size="12">2348 = Easting (Read RIGHT)</text>
  <text x="310" y="144" fill="#e4ebf1" font-family="sans-serif" font-size="12">0648 = Northing (Read UP)</text>
  <text x="310" y="174" fill="#9fb0bf" font-family="monospace" font-size="11">4-digit=1km | 6-digit=100m | 8-digit=10m</text>
  <text x="310" y="194" fill="#9fb0bf" font-family="monospace" font-size="11">Declination: LARS (Left Add / Right Sub)</text>
</svg>
