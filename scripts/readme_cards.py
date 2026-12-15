"""Builds the banner and feature cards for each project README, in the same style as the profile.
Run: python scripts/readme_cards.py <folder with the cloned repos>. Writes <repo>/.github/readme/{banner,features}.svg."""
import random, sys
from pathlib import Path
from xml.sax.saxutils import escape
from build import DIM, FONT5x7, LEVELS, ACCENT, W, cell, section_title, svg, text

REPOS = {
    "StarBoard": {
        "name": "STARBOARD", "tagline": "Real-time dashboard for a Starlink dish and router",
        "meta": "Rust · tokio · axum · tonic · wry · v2.0.0 · MIT", "cmd": "starboard --server",
        "rows": [
            ("live · 1 s", "PoP latency, dropped pings, traffic, signal quality, alerts, outages"),
            ("15 minutes", "traffic, latency P50/P90/P99, dish power draw from its 1 Hz history"),
            ("sky map", "obstruction map, current and ideal pointing, azimuth, elevation, tilt"),
            ("event log", "outages, packet loss and Ethernet alerts since boot, on a timeline"),
            ("history", "one point per minute, 7 days kept in metrics.jsonl"),
            ("speed test", "on demand or scheduled against Cloudflare, kept in speedtests.jsonl"),
            ("router", "public/CGNAT IP, pings, PoE power, Wi-Fi radio temps, devices"),
            ("system", "hardware, firmware, GPS, bandwidth limits, snow melt, boot timings"),
        ],
    },
    "nexum": {
        "name": "NEXUM", "tagline": "Custom items, blocks and furniture for Paper, no client mods",
        "meta": "Java 25 · Paper 26.3 / 26.4 · Gradle · 0.1.0-SNAPSHOT", "cmd": "/nexum",
        "rows": [
            ("items", "YAML items: MiniMessage names, vanilla components, templates, extends"),
            ("blocks", "real server blocks shown through note block states: tool, tier, facing"),
            ("furniture", "client-only display entities, barrier hitboxes, seats, rotation"),
            ("pack", "models generated, PNGs optimized losslessly, overlays per version"),
            ("delivery", "built-in HTTP host with rate limit or external URL, sent on join"),
            ("menu", "in-game catalog with search: click an item to get it"),
            ("uninstall", "turns every custom block back into a vanilla fallback"),
            ("api", "NexumApi, plus events when items load and when the pack is ready"),
        ],
    },
    "DoorPlus": {
        "name": "DOOR+", "tagline": "Big animated doors for Paper",
        "meta": "Java 21 · Paper 1.21.4+ · v1.0.0 · BuiltByBit · Voxel Shop", "cmd": "cat CHANGELOG.md",
        "rows": [
            ("13 types", "big door, drawbridge, portcullis, garage, revolving, windmill, clock…"),
            ("animation", "block_display (default) or falling_block; collision none/shulker/push"),
            ("access", "private, restricted or public; roles, LuckPerms, WorldGuard regions"),
            ("triggers", "blocks, redstone, proximity, entities, custom furniture, NPCs"),
            ("extras", "keys, door groups, auto-close, per-door speed, block protection"),
            ("storage", "SQLite or MySQL/MariaDB with migrations and an anti-crash journal"),
            ("hooks", "PlaceholderAPI, WorldGuard, ItemsAdder, Nexo, Oraxen, CraftEngine"),
            ("migration", "imports doors, owners and power blocks from BigDoors v1"),
        ],
    },
    "DoorPlus-API": {
        "name": "DOOR+ API", "tagline": "Public API of Door+ for your own Paper plugins",
        "meta": "Java 21 · Paper 1.21.4+ · JitPack · semantic versioning", "cmd": "DoorPlusProvider.get()",
        "rows": [
            ("doors()", "lookup by id, name, owner, location or chunk; toggle, create, delete"),
            ("access()", "roleOf, canUse, grant, revoke"),
            ("triggers()", "lookup, add, remove, activate"),
            ("groups()", "lookup, toggle every door of a group"),
            ("hooks()", "protection, custom content and NPC providers, removed on disable"),
            ("events", "12 sync events: create, delete, pre-toggle, access, owner, triggers"),
            ("threads", "lookups from any thread; futures complete on the main thread"),
        ],
    },
    "DoorPlus-Wiki": {
        "name": "DOOR+ WIKI", "tagline": "Documentation of Door+, big animated doors for Paper",
        "meta": "MkDocs Material · GitHub Pages · PDF export", "cmd": "mkdocs serve",
        "rows": [
            ("start", "installation, your first door, import from BigDoors"),
            ("doors", "the 13 door types, creating, editing, menus, movement"),
            ("access", "privacy and roles, triggers, keys, door groups"),
            ("integrations", "LuckPerms, WorldGuard, PlaceholderAPI, custom blocks, NPCs"),
            ("reference", "commands, permissions, configuration, placeholders, storage"),
            ("developers", "public API, events, extensions"),
            ("help", "FAQ, troubleshooting, changelog, licence and privacy"),
        ],
    },
    "matematica-discreta-esercizi": {
        "name": "STUDIO", "tagline": "Exam exercises explained step by step",
        "meta": "HTML · CSS · JavaScript · installable PWA · Vercel", "cmd": "open index.html",
        "rows": [
            ("discreta", "Discrete Maths: combinatorics, recurrences, RSA, graphs, sums…"),
            ("exams", "past exams solved step by step, with a “why?” for each step"),
            ("palestra", "exercise generators for endless practice"),
            ("simulation", "timed exam simulation"),
            ("formulario", "printable formula sheet"),
            ("offline", "installable app with a service worker"),
            ("sync", "progress synced between two devices over WebRTC, no account"),
            ("logica e reti", "Logic and Digital Circuits section, coming next"),
        ],
    },
    "DiskBoard": {
        "name": "DISKBOARD", "tagline": "Disk usage analyzer for Windows",
        "meta": "C# · .NET 8 · WinForms", "cmd": "DiskBoard.exe",
        "rows": [
            ("scan", "parallel scan of a whole drive with Parallel.ForEach"),
            ("stats", "total capacity, used and free space cards, usage bar"),
            ("tree", "searchable tree view, subfolders loaded on demand"),
            ("explore", "click to expand, double-click to open in Explorer"),
            ("bars", "color-coded size bars: red, orange, purple, green"),
            ("smooth", "owner-drawn TreeView, cached GDI+ brushes, debounced search"),
        ],
    },
}


def banner(repo, name, tagline, meta, out):
    cols = len(name) * 6 - 1
    pitch = min(14, (W - 56) // cols)
    parts, delays = [], []
    for i, ch in enumerate(name):
        for r, row in enumerate(FONT5x7[ch]):
            for c, on in enumerate(row):
                x = i * 6 + c
                d = 0.3 + x * 0.05 if on == "#" else None
                parts.append(cell(28 + x * pitch, 32 + r * pitch, pitch - 3, ACCENT if d else DIM, d))
                if d:
                    delays.append(d)
    # free space right of the name: a small contribution-style grid
    gx = 28 + cols * pitch + 2 * pitch
    rng = random.Random(repo)
    grid_cols = (W - 28 - gx) // pitch
    for x in range(grid_cols if grid_cols >= 4 else 0):  # a 1-3 column sliver looks like a glitch
        for r in range(7):
            level = rng.choice([0, 0, 1, 1, 2, 3, 4])
            parts.append(cell(gx + x * pitch, 32 + r * pitch, pitch - 3, LEVELS[level], None if level == 0 else 0.3 + rng.uniform(0, 2.5)))
    y = 32 + 7 * pitch + 40
    parts.append(text(28, y, escape(tagline), "b", 0.3 + cols * 0.05, ' font-size="18"'))
    parts.append(cell(28, y + 18, 9, ACCENT) + text(44, y + 27, escape(meta), "m", 0.6 + cols * 0.05))
    delays.append(0.6 + cols * 0.05)
    svg("banner", y + 50, "\n".join(parts), delays, out)


def features(rows, cmd, out):
    desc_x = 50 + int(max(len(label) for label, _ in rows) * 8.5) + 24
    parts, delays = [section_title("features", cmd)], []
    for i, (label, desc) in enumerate(rows):
        assert desc_x + len(desc) * 7.9 < W - 20, f"row too long for the card: {desc}"
        d, y = 0.4 + i * 0.35, 74 + i * 34
        parts.append(cell(30, y - 9, 10, ACCENT, d))
        parts.append(text(50, y, escape(label), "b", d + 0.1, ' font-size="14"'))
        parts.append(text(desc_x, y, escape(desc), "m", d + 0.2))
        delays.append(d + 0.2)
    svg("features", 74 + 34 * len(rows) - 6, "\n".join(parts), delays, out)


def main(root):
    for repo, spec in REPOS.items():
        out = Path(root) / repo / ".github" / "readme"
        out.mkdir(parents=True, exist_ok=True)
        banner(repo, spec["name"], spec["tagline"], spec["meta"], out)
        features(spec["rows"], spec["cmd"], out)


if __name__ == "__main__":
    main(sys.argv[1])
