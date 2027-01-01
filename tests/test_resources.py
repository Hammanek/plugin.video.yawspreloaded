import ast
from pathlib import Path
import re
from types import SimpleNamespace
import unittest
import xml.etree.ElementTree as ET

from yawsp_app.runtime import KodiRuntime


ROOT = Path(__file__).resolve().parents[1]
CATALOGS = {
    "cs_CZ": ROOT / "resources/language/resource.language.cs_cz/strings.po",
    "sk_SK": ROOT / "resources/language/resource.language.sk_sk/strings.po",
    "en_GB": ROOT / "resources/language/resource.language.en_gb/strings.po",
}

# New IDs are allocated sequentially, with wording derived from the existing UI.
# English intentionally uses the msgid fallback and therefore has empty msgstr values.
TMDB_STRINGS = (
    (30400, "To connect to TMDB, enter an API key in the settings.",
     "Pro připojení k TMDB je třeba vyplnit API Key v nastavení.",
     "Na pripojenie k TMDB je potrebné vyplniť API Key v nastavení."),
    (30401, "Invalid TMDB API key or expired session; check the settings.",
     "Neplatný TMDB API klíč nebo vypršené přihlášení – zkontroluj nastavení.",
     "Neplatný TMDB API kľúč alebo vypršané prihlásenie – skontroluj nastavenie."),
    (30402, "Error loading", "Chyba při načítání", "Chyba pri načítavaní"),
    (30403, "Scan the QR code with your phone and approve access",
     "Naskenujte QR kód telefonem a schvalte přístup",
     "Naskenujte QR kód telefónom a schváľte prístup"),
    (30404, "Approve access in your browser: {0}",
     "Schvalte přístup v prohlížeči: {0}",
     "Schváľte prístup v prehliadači: {0}"),
    (30405, "Successfully connected to TMDB!", "Úspěšně připojeno k TMDB!",
     "Úspešne pripojené k TMDB!"),
    (30406, "Authentication timed out.", "Čas na ověření vypršel.",
     "Čas na overenie vypršal."),
    (30407, "Could not connect to TMDB: {0}",
     "Připojení k TMDB se nezdařilo: {0}",
     "Pripojenie k TMDB sa nepodarilo: {0}"),
    (30408, "Unknown title", "Neznámý název", "Neznámy názov"),
    (30409, "Season {0} ({1} episodes)", "Sezóna {0} ({1} epizod)",
     "Séria {0} ({1} epizód)"),
    (30410, "Season {0}", "Sezóna {0}", "Séria {0}"),
    (30411, "Connect to TMDB before using this action.",
     "Pro tuto akci se nejprve připojte k TMDB.",
     "Pre túto akciu sa najprv pripojte k TMDB."),
    (30412, "Error removing from watchlist", "Chyba při odstraňování z watchlistu",
     "Chyba pri odstraňovaní z watchlistu"),
    (30413, "Watched and removed from watchlist",
     "Zhlédnuto a odstraněno z watchlistu", "Zhliadnuté a odstránené z watchlistu"),
    (30414, "Search original title", "Vyhledat původní název",
     "Vyhľadať pôvodný názov"),
    (30415, "Play trailer", "Přehrát trailer", "Prehrať trailer"),
    (30416, "Mark as watched", "Označit jako zhlédnuté",
     "Označiť ako zhliadnuté"),
    (30417, "Watchlist is empty", "Watchlist je prázdný", "Watchlist je prázdny"),
    (30418, "TMDB Watchlist", "TMDB Watchlist", "TMDB Watchlist"),
    (30419, "Connect to TMDB in the add-on settings...",
     "Připojit k TMDB v nastavení doplňku...",
     "Pripojiť k TMDB v nastavení doplnku..."),
    (30420, "Connect to TMDB in the add-on settings to view your watchlist.",
     "Pro zobrazení watchlistu se připojte k TMDB v nastavení doplňku.",
     "Pre zobrazenie watchlistu sa pripojte k TMDB v nastavení doplnku."),
    (30421, "Movies", "Filmy", "Filmy"),
    (30422, "TV shows", "Seriály", "Seriály"),
    (30423, "No trailer was found.", "Trailer nebyl nalezen.",
     "Trailer nebol nájdený."),
    (30424, "The trailer could not be loaded.", "Trailer se nepodařilo načíst.",
     "Trailer sa nepodarilo načítať."),
    (30425, "Install the YouTube add-on to play trailers.",
     "Pro přehrání traileru nainstalujte doplněk YouTube.",
     "Na prehratie traileru nainštalujte doplnok YouTube."),
    (30426, "TMDB", "TMDB", "TMDB"),
    (30427, "TMDB API Key", "TMDB API Key", "TMDB API Key"),
    (30428, "Connect to TMDB...", "Připojit k TMDB...", "Pripojiť k TMDB..."),
    (30429, "Watchlist sort order", "Řazení watchlistu", "Zoradenie watchlistu"),
    (30430, "Hide unreleased movies", "Skrýt zatím nevydané filmy",
     "Skryť zatiaľ nevydané filmy"),
    (30431, "TMDB Access Token", "TMDB Access Token", "TMDB Access Token"),
    (30432, "TMDB Account ID", "TMDB Account ID", "TMDB Account ID"),
)
TMDB_IDS = {entry[0] for entry in TMDB_STRINGS}
JOB_STRINGS = (
    (30433, "Download queued", "Stahování zařazeno do fronty",
     "Sťahovanie zaradené do fronty"),
    (30437, "Download could not be queued",
     "Stahování se nepodařilo zařadit do fronty",
     "Sťahovanie sa nepodarilo zaradiť do fronty"),
)
JOB_IDS = {entry[0] for entry in JOB_STRINGS}
UX_STRINGS = (
    (30438, "Refresh", "Obnovit", "Obnoviť"),
    (30439, "Local cache", "Místní mezipaměť", "Miestna vyrovnávacia pamäť"),
    (30440, "No matching files found", "Žádné výsledky", "Žiadne výsledky"),
)
UX_IDS = {entry[0] for entry in UX_STRINGS}
DISCOVERY_STRINGS = (
    (30441, "Discover", "Objevit", "Objaviť"),
    (30442, "Popular", "Populární", "Populárne"),
    (30443, "Top rated", "Nejlépe hodnocené", "Najlepšie hodnotené"),
)
DISCOVERY_IDS = {entry[0] for entry in DISCOVERY_STRINGS}
APPEARANCE_STRINGS = (
    (30444, "Appearance", "Vzhled", "Vzhľad"),
    (30445, "Interface layout", "Režim rozhraní", "Režim rozhrania"),
    (30446, "Classic", "Klasický", "Klasický"),
    (30447, "Netflix-like", "Netflix-like", "Netflix-like"),
    (30448, "Starting Netflix-like mode", "Spouštím Netflix-like režim…", "Spúšťam Netflix-like režim…"),
    (30449, "Netflix-like mode was closed", "Netflix-like režim byl ukončen", "Netflix-like režim bol ukončený"),
)
APPEARANCE_IDS = {entry[0] for entry in APPEARANCE_STRINGS}
NOCTURNE_STRINGS = (
    (30450, "Home", "Domů", "Domov"),
    (30452, "Find on Webshare", "Najít na Webshare", "Nájsť na Webshare"),
    (30456, "view all ›", "zobrazit vše ›", "zobraziť všetko ›"),
    (30457, "No titles", "Žádné tituly", "Žiadne tituly"),
    (30458, "Play", "Přehrát", "Prehrať"),
    (30459, "My list", "Můj seznam", "Môj zoznam"),
    (30460, "CONTINUE WATCHING", "POKRAČOVAT VE SLEDOVÁNÍ", "POKRAČOVAŤ V SLEDOVANÍ"),
    (30461, "My watchlist", "Můj watchlist", "Môj watchlist"),
    (30462, "Trailer", "Trailer", "Trailer"),
    (30463, "Search", "Hledat", "Hľadať"),
    (30464, "Popular movies", "Populární filmy", "Populárne filmy"),
    (30465, "Show seasons", "Zobrazit sezóny", "Zobraziť série"),
    (30466, "Loading…", "Načítám…", "Načítavam…"),
    (30467, "S{0:02d}E{1:02d}", "S{0:02d}E{1:02d}", "S{0:02d}E{1:02d}"),
    (30468, "{0} min", "{0} min", "{0} min"),
    (30469, "{0} episode", "{0} epizoda", "{0} epizóda"),
    (30470, "{0} episodes", "{0} epizody", "{0} epizódy"),
    (30471, "{0} episodes", "{0} epizod", "{0} epizód"),
    (30473, "Queue is empty", "Fronta je prázdná", "Fronta je prázdna"),
    (30474, "History is empty", "Historie je prázdná", "História je prázdna"),
)
NOCTURNE_STRINGS += (
    (30475, "Show episodes", "Zobrazit epizody", "Zobraziť epizódy"),
)
NOCTURNE_STRINGS += (
    (30476, "Try again", "Zkusit znovu", "Skúsiť znova"),
    (30477, "TMDB communication failed", "Chyba při komunikaci s TMDB API", "Chyba komunikácie s TMDB API"),
    (30478, "Added to queue", "Přidáno do fronty", "Pridané do fronty"),
    (30479, "Removed from queue", "Odebráno z fronty", "Odobrané z fronty"),
    (30480, "Top-rated movies", "Nejlépe hodnocené filmy", "Najlepšie hodnotené filmy"),
    (30481, "Popular shows", "Populární seriály", "Populárne seriály"),
    (30482, "Top-rated shows", "Nejlépe hodnocené seriály", "Najlepšie hodnotené seriály"),
    (30483, "Add to queue", "Přidat do fronty", "Pridať do fronty"),
    (30484, "Remove from queue", "Odebrat z fronty", "Odobrať z fronty"),
)
NOCTURNE_STRINGS += (
    (30485, "My movies", "Moje filmy", "Moje filmy"),
    (30486, "My TV shows", "Moje seriály", "Moje seriály"),
    (30487, "Preparing playback · measuring download speed… · {0}%", "Příprava přehrávání · měřím rychlost stahování… · {0} %", "Príprava prehrávania · meriam rýchlosť sťahovania… · {0} %"),
    (30488, "Preparing playback · estimated start in {0} · {1}%", "Příprava přehrávání · odhad spuštění za {0} · {1} %", "Príprava prehrávania · odhad spustenia za {0} · {1} %"),
    (30489, "Preparing playback · measuring download speed…", "Příprava přehrávání · měřím rychlost stahování…", "Príprava prehrávania · meriam rýchlosť sťahovania…"),
    (30490, "This file cannot be played with a free account", "Tento soubor nelze s free účtem přehrát", "Tento súbor nemožno prehrať s free účtom"),
)
NOCTURNE_IDS = {entry[0] for entry in NOCTURNE_STRINGS}
LOCAL_LIBRARY_STRINGS = (
    (30491, "Local library", "Lokální knihovna", "Lokálna knižnica"),
    (30492, "Network path (SMB)", "Síťová cesta (SMB)", "Sieťová cesta (SMB)"),
    (30493, "Username", "Uživatelské jméno", "Používateľské meno"),
    (30494, "Password", "Heslo", "Heslo"),
    (30495, "Movies", "Filmy", "Filmy"),
    (30496, "TV shows", "Seriály", "Seriály"),
    (30497, "Set up the local library in settings", "Nastavte lokální knihovnu v nastavení doplňku", "Nastavte lokálnu knižnicu v nastavení doplnku"),
    (30498, "No local videos found", "Nebyly nalezeny žádné lokální video soubory", "Neboli nájdené žiadne lokálne video súbory"),
    (30499, "Local library unavailable", "Lokální knihovna není dostupná", "Lokálna knižnica nie je dostupná"),
    (30500, "Some folders could not be read", "Některé složky se nepodařilo přečíst", "Niektoré priečinky sa nepodarilo prečítať"),
    (30501, "Unrecognized", "Nerozpoznáno", "Nerozpoznané"),
    (30502, "Local file cannot be played", "Lokální soubor nelze přehrát", "Lokálny súbor nemožno prehrať"),
)
LOCAL_LIBRARY_IDS = {entry[0] for entry in LOCAL_LIBRARY_STRINGS}


def load_catalog(language):
    path = CATALOGS[language]
    text = path.read_bytes().decode("utf-8", errors="strict")
    entries = {}
    current_id = None
    for line in text.splitlines():
        match = re.fullmatch(r'msgctxt "#(\d+)"', line)
        if match:
            current_id = int(match.group(1))
            if current_id in entries:
                raise AssertionError(
                    "duplicate msgctxt #{0} in {1}".format(current_id, path)
                )
            entries[current_id] = {"msgid": None, "msgstr": None}
        elif current_id is not None and line.startswith("msgid "):
            entries[current_id]["msgid"] = ast.literal_eval(line[6:])
        elif current_id is not None and line.startswith("msgstr "):
            entries[current_id]["msgstr"] = ast.literal_eval(line[7:])
    return text, entries


def production_trees():
    paths = [ROOT / "main.py", ROOT / "yawsp.py", ROOT / "netflix_home.py"]
    paths.extend(sorted((ROOT / "yawsp_app").glob("*.py")))
    for path in paths:
        yield path, ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))


def production_mapping_names():
    names = {}
    for path, tree in production_trees():
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign) or len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
                continue
            value = node.value
            if not (isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id == "MappingProxyType" and len(value.args) == 1 and isinstance(value.args[0], ast.Dict)):
                continue
            values = {item.value for item in value.args[0].values if isinstance(item, ast.Constant) and isinstance(item.value, int)}
            names.setdefault(node.targets[0].id, set()).update(values)
    return names


def numeric_argument(node, static_names):
    if isinstance(node, ast.Constant) and isinstance(node.value, int):
        return {node.value}
    if isinstance(node, ast.Name):
        return static_names.get(node.id, set())
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
        return static_names.get(node.value.id, set())
    return set()


def localization_references(tree, mapping_names=None):
    """Resolve direct Kodi calls and calls through KodiRuntime.localized."""
    static_names = dict(mapping_names or {})
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target, value = node.targets[0], node.value
            if isinstance(target, ast.Name) and isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id == "MappingProxyType" and len(value.args) == 1 and isinstance(value.args[0], ast.Dict):
                values = set().union(*(numeric_argument(item, static_names) for item in value.args[0].values))
            elif isinstance(target, ast.Name):
                values = numeric_argument(value, static_names)
                if values:
                    static_names.setdefault(target.id, set()).update(values)
        elif isinstance(node, ast.For) and isinstance(node.target, ast.Tuple):
            if isinstance(node.iter, (ast.Tuple, ast.List)):
                for index, target in enumerate(node.target.elts):
                    if not isinstance(target, ast.Name):
                        continue
                    for row in node.iter.elts:
                        if isinstance(row, (ast.Tuple, ast.List)) and index < len(row.elts):
                            values = numeric_argument(row.elts[index], static_names)
                            static_names.setdefault(target.id, set()).update(values)

    references = set()
    unresolved = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr not in ("getLocalizedString", "localized") or not node.args:
            continue
        values = numeric_argument(node.args[0], static_names)
        if values:
            references.update(values)
        elif not (
            node.func.attr == "getLocalizedString"
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id == "string_id"
        ):
            unresolved.append((node.lineno, node.func.attr))
    return references, unresolved


class CatalogAddon:
    """Expose real PO entries through Kodi's localized-string boundary."""

    def __init__(self, entries):
        self.entries = entries

    def getLocalizedString(self, string_id):
        entry = self.entries[string_id]
        return entry["msgstr"] or entry["msgid"]


class ResourceContractTests(unittest.TestCase):
    def test_catalogs_are_strict_utf8_without_replacement_or_duplicate_ids(self):
        for language in CATALOGS:
            with self.subTest(language=language):
                text, _ = load_catalog(language)
                self.assertNotIn("\ufffd", text, CATALOGS[language])

    def test_legacy_references_and_english_progress_fallback(self):
        for language in CATALOGS:
            with self.subTest(language=language):
                _, entries = load_catalog(language)
                self.assertIn(30007, entries)
                self.assertIn(30216, entries)
                self.assertEqual(entries[30007]["msgid"], "Search")
                self.assertEqual(entries[30216]["msgid"], "Search in Backup DB")
                self.assertEqual(entries[30043]["msgid"], "Notify progress")
        _, english = load_catalog("en_GB")
        self.assertEqual(english[30043]["msgstr"], "")

    def test_sequential_tmdb_ids_have_exact_wording_in_real_catalogs(self):
        self.assertEqual(TMDB_IDS, set(range(30400, 30433)))
        for language, translation_index in (("cs_CZ", 2), ("sk_SK", 3), ("en_GB", None)):
            with self.subTest(language=language):
                _, entries = load_catalog(language)
                self.assertEqual(set(), TMDB_IDS - set(entries))
                for string_id, msgid, czech, slovak in TMDB_STRINGS:
                    with self.subTest(language=language, string_id=string_id):
                        self.assertEqual(entries[string_id]["msgid"], msgid)
                        if translation_index is None:
                            self.assertEqual(entries[string_id]["msgstr"], "")
                        else:
                            expected = (czech, slovak)[translation_index - 2]
                            self.assertEqual(entries[string_id]["msgstr"], expected)

    def test_sequential_download_job_ids_have_exact_wording_in_real_catalogs(self):
        self.assertEqual(JOB_IDS, {30433, 30437})
        for language, translation_index in (("cs_CZ", 2), ("sk_SK", 3), ("en_GB", None)):
            with self.subTest(language=language):
                _, entries = load_catalog(language)
                self.assertTrue({30434, 30435, 30436}.isdisjoint(entries))
                for string_id, msgid, czech, slovak in JOB_STRINGS:
                    with self.subTest(language=language, string_id=string_id):
                        self.assertEqual(entries[string_id]["msgid"], msgid)
                        expected = "" if translation_index is None else (czech, slovak)[translation_index - 2]
                        self.assertEqual(entries[string_id]["msgstr"], expected)

    def test_watchlist_and_empty_search_ux_ids_have_exact_native_wording(self):
        self.assertEqual(UX_IDS, {30438, 30439, 30440})
        for language, translation_index in (("cs_CZ", 2), ("sk_SK", 3), ("en_GB", None)):
            with self.subTest(language=language):
                _, entries = load_catalog(language)
                for string_id, msgid, czech, slovak in UX_STRINGS:
                    with self.subTest(language=language, string_id=string_id):
                        self.assertEqual(entries[string_id]["msgid"], msgid)
                        expected = "" if translation_index is None else (czech, slovak)[translation_index - 2]
                        self.assertEqual(entries[string_id]["msgstr"], expected)

    def test_discovery_ids_have_exact_native_wording(self):
        self.assertEqual(DISCOVERY_IDS, {30441, 30442, 30443})
        for language, translation_index in (("cs_CZ", 2), ("sk_SK", 3), ("en_GB", None)):
            with self.subTest(language=language):
                _, entries = load_catalog(language)
                for string_id, msgid, czech, slovak in DISCOVERY_STRINGS:
                    with self.subTest(language=language, string_id=string_id):
                        self.assertEqual(entries[string_id]["msgid"], msgid)
                        expected = "" if translation_index is None else (czech, slovak)[translation_index - 2]
                        self.assertEqual(entries[string_id]["msgstr"], expected)

    def test_appearance_ids_have_exact_native_wording(self):
        self.assertEqual(APPEARANCE_IDS, set(range(30444, 30450)))
        for language, translation_index in (("cs_CZ", 2), ("sk_SK", 3), ("en_GB", None)):
            with self.subTest(language=language):
                _, entries = load_catalog(language)
                for string_id, msgid, czech, slovak in APPEARANCE_STRINGS:
                    with self.subTest(language=language, string_id=string_id):
                        self.assertEqual(entries[string_id]["msgid"], msgid)
                        expected = "" if translation_index is None else (czech, slovak)[translation_index - 2]
                        self.assertEqual(entries[string_id]["msgstr"], expected)

    def test_nocturne_ids_have_exact_native_wording(self):
        self.assertEqual(NOCTURNE_IDS, set(NOCTURNE_STRINGS[index][0] for index in range(len(NOCTURNE_STRINGS))))
        for language, translation_index in (("cs_CZ", 2), ("sk_SK", 3), ("en_GB", None)):
            with self.subTest(language=language):
                _, entries = load_catalog(language)
                for string_id, msgid, czech, slovak in NOCTURNE_STRINGS:
                    with self.subTest(language=language, string_id=string_id):
                        self.assertEqual(entries[string_id]["msgid"], msgid)
                        expected = "" if translation_index is None else (czech, slovak)[translation_index - 2]
                        self.assertEqual(entries[string_id]["msgstr"], expected)

    def test_local_library_ids_have_exact_native_wording(self):
        self.assertEqual(LOCAL_LIBRARY_IDS, set(range(30491, 30503)))
        for language, translation_index in (("cs_CZ", 2), ("sk_SK", 3), ("en_GB", None)):
            with self.subTest(language=language):
                _, entries = load_catalog(language)
                for string_id, msgid, czech, slovak in LOCAL_LIBRARY_STRINGS:
                    with self.subTest(language=language, string_id=string_id):
                        self.assertEqual(entries[string_id]["msgid"], msgid)
                        expected = "" if translation_index is None else (czech, slovak)[translation_index - 2]
                        self.assertEqual(entries[string_id]["msgstr"], expected)

    def test_local_library_settings_and_both_skin_navigation_controls_exist(self):
        settings = ET.parse(str(ROOT / "resources/settings.xml")).getroot()
        values = {setting.get("id"): setting for setting in settings.iter("setting")}
        for setting_id, label in (("local_path", "30492"), ("local_username", "30493"), ("local_password", "30494")):
            with self.subTest(setting_id=setting_id):
                self.assertEqual(values[setting_id].get("label"), label)
        self.assertEqual(values["local_password"].get("option"), "hidden")
        self.assertEqual(values["local_path"].get("type"), "folder")
        for filename in ("NetflixHome.xml", "NetflixFontsetHome.xml"):
            with self.subTest(filename=filename):
                path = ROOT / "resources/skins/default/720p" / filename
                identifiers = [control.get("id") for control in ET.parse(str(path)).getroot().iter("control")]
                self.assertEqual(1, identifiers.count("2009"))
                for control_id in range(2001, 2010):
                    self.assertIn(str(control_id), identifiers)
                controls = {
                    control.get("id"): control
                    for control in ET.parse(str(path)).getroot().iter("control")
                }
                for control_id in range(2001, 2010):
                    with self.subTest(filename=filename, control_id=control_id):
                        control = controls[str(control_id)]
                        self.assertEqual(control.findtext("align"), "center")
                        self.assertEqual(control.findtext("aligny"), "center")
                        self.assertEqual(control.findtext("textoffsetx"), "8")
                        if control_id in (2006, 2007, 2008):
                            self.assertEqual(control.findtext("width"), "auto")

    def test_all_settings_numeric_labels_and_lvalues_resolve(self):
        settings = ET.parse(str(ROOT / "resources/settings.xml")).getroot()
        references = set()
        new_tmdb_labels = set()
        for element in settings.iter():
            label = element.get("label")
            if label and label.isdigit():
                references.add(int(label))
                if int(label) >= 30400:
                    new_tmdb_labels.add(int(label))
            lvalues = element.get("lvalues")
            if lvalues:
                values = lvalues.split("|")
                self.assertTrue(all(value.isdigit() for value in values), lvalues)
                references.update(int(value) for value in values)
        self.assertEqual(new_tmdb_labels, set(range(30426, 30433)) | {30444, 30445} | set(range(30491, 30495)))
        for language in CATALOGS:
            with self.subTest(language=language):
                _, entries = load_catalog(language)
                self.assertEqual(set(), references - set(entries))

    def test_nocturne_is_default_ui_mode(self):
        settings = ET.parse(str(ROOT / "resources/settings.xml")).getroot()
        ui_mode = next(setting for setting in settings.iter("setting") if setting.get("id") == "ui_mode")
        self.assertEqual(ui_mode.get("default"), "1")

    def test_original_branding_and_icon_are_preserved(self):
        addon = ET.parse(str(ROOT / "addon.xml")).getroot()
        self.assertEqual(addon.get("name"), "YAWsP Reloaded")
        self.assertEqual(addon.get("id"), "plugin.video.yawspreloaded")
        icon = (ROOT / "resources/icon.png").read_bytes()[:24]
        self.assertEqual(icon[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(icon[16:24], (512).to_bytes(4, "big") * 2)

    def test_static_localization_references_resolve_through_existing_adapter(self):
        references = set()
        unresolved = []
        mapping_names = production_mapping_names()
        for path, tree in production_trees():
            file_references, file_unresolved = localization_references(tree, mapping_names)
            references.update(file_references)
            unresolved.extend((str(path),) + item for item in file_unresolved)
        self.assertEqual([], unresolved)
        self.assertIn(30007, references)
        self.assertTrue(TMDB_IDS - set(range(30426, 30433)) <= references)
        self.assertTrue(JOB_IDS <= references)
        self.assertTrue(UX_IDS <= references)
        self.assertTrue({30441, 30442, 30443, 30449} <= references)
        for language in CATALOGS:
            with self.subTest(language=language):
                _, entries = load_catalog(language)
                self.assertEqual(set(), references - set(entries))
                runtime = SimpleNamespace(addon=CatalogAddon(entries))
                for string_id in sorted(references):
                    self.assertTrue(KodiRuntime.localized(runtime, string_id))

    def test_tmdb_visible_sinks_have_no_hardcoded_text(self):
        path = ROOT / "yawsp_app/tmdb_ui.py"
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        references, unresolved = localization_references(tree)
        self.assertEqual([], unresolved)
        self.assertEqual(set(range(30400, 30426)) | {30438, 30439, 30441}, references)

        violations = []

        def check_text(expression, line, sink):
            if isinstance(expression, ast.Constant) and isinstance(expression.value, str):
                if any(character.isalpha() for character in expression.value):
                    violations.append((line, sink, expression.value))
            elif isinstance(expression, ast.IfExp):
                check_text(expression.body, line, sink)
                check_text(expression.orelse, line, sink)
            elif isinstance(expression, ast.BoolOp):
                for value in expression.values:
                    check_text(value, line, sink)
            elif isinstance(expression, ast.BinOp):
                check_text(expression.left, line, sink)
                check_text(expression.right, line, sink)
            elif isinstance(expression, ast.JoinedStr):
                for value in expression.values:
                    check_text(value, line, sink)
            elif (
                isinstance(expression, ast.Call)
                and isinstance(expression.func, ast.Attribute)
                and expression.func.attr == "format"
            ):
                check_text(expression.func.value, line, sink)

        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            method = node.func.attr
            if method == "notify" and node.args:
                check_text(node.args[0], node.lineno, method)
            elif method == "set_category" and node.args:
                check_text(node.args[0], node.lineno, method)
            elif method in ("list_item", "setInfo"):
                for keyword in node.keywords:
                    if keyword.arg == "label":
                        check_text(keyword.value, node.lineno, method + ".label")
                    elif keyword.arg == "title":
                        check_text(keyword.value, node.lineno, method + ".title")
            elif method == "addContextMenuItems" and node.args:
                for command in ast.walk(node.args[0]):
                    if isinstance(command, (ast.Tuple, ast.List)) and command.elts:
                        check_text(command.elts[0], node.lineno, method)
        self.assertEqual([], violations)


if __name__ == "__main__":
    unittest.main()
