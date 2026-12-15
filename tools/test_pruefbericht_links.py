# -*- coding: utf-8 -*-
"""The Prüfbericht names people by entry number, and a suspected double entry
can be looked at in the tree.

`linkIds` turns every number of an existing person into a button that opens
their sheet - "#12" as well as the older "Person 12".  `pairOf` picks the two
entries a duplicate finding is about; "X ist mit A und mit B verheiratet" is
about A and B, not X.  Both run here in node against the page's own code.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
VORLAGE = os.path.join(HIER, "temp" + "late.html")


def vorlage() -> str:
    with open(VORLAGE, encoding="utf-8") as fh:
        return fh.read()


def teil(text: str, muster: str) -> str:
    treffer = re.search(muster, text, re.S)
    if not treffer:
        raise AssertionError("nicht gefunden: " + muster)
    return treffer.group(0)


FAELLE_PAAR = [
    ("Ilvi Feldkamp (#12, *1704) und Ilvi Feldkamp (#34, *1704) sind dieselbe Person, "
     "zweimal erfasst - gemeinsam: Zorbas Quendel (#5).", [12, 34]),
    ("Zorbas Quendel (#5) ist mit Ilvi Feldkamp (#12) und mit Ilvi Feldkamp (#34) verheiratet "
     "- das ist vermutlich derselbe Mensch, doppelt erfasst.", [12, 34]),
    ("Ilvi Feldkamp (#12) und Ilvi Feldkamp (#34): gleicher Name und Jahrgang, aber "
     "verschiedene Angehoerige - vermutlich zwei verschiedene Personen.", [12, 34]),
    ("Zorbas Quendel (#5): Lebensalter 106 Jahre (1700-1806).", None),
    ("Ilvi Feldkamp (#12) und Xaver Lindwurm (#99) sind dieselbe Person, zweimal erfasst.", None),
    # #66 merged away: the next number in the sentence must not take its place
    ("Ilvi Feldkamp (#12, *1704) und Ilvi Feldkamp (#66, *1704) sind dieselbe Person, "
     "zweimal erfasst - gemeinsam: Zorbas Quendel (#5).", None),
    # the newer sentence names the spouse last - still the first two numbers
    ("Ilvi Feldkamp (#12) und Ilvi Feldkamp (#34) sind dieselbe Person, zweimal erfasst "
     "- beide mit Zorbas Quendel (#5) verheiratet.", [12, 34]),
]


class TestSeite(unittest.TestCase):

    def setUp(self):
        self.s = vorlage()

    def lauf(self, code: str):
        node = shutil.which("node")
        if not node:
            self.skipTest("node nicht gefunden")
        # node writes UTF-8 whatever the console's code page says
        out = subprocess.run([node, "-e", code], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_jede_nummer_ist_ein_knopf(self):
        code = "\n".join([
            "const BY_ID = new Map([[5, {}], [12, {}]]); var PAPIERKORB = {eintraege: []};",
            teil(self.s, r"const namedIn = text => [^\n]*;"),
            teil(self.s, r"function whereGone\(id\)\{.*?\n\}"),
            teil(self.s, r"function linkIds\(s, finding\)\{.*?\n\}"),
            "console.log(JSON.stringify([",
            "  linkIds('Zorbas (#5) und Ilvi (#12)'),",
            "  linkIds('Person 12 (Ilvi): Erzaehltext'),",
            "  linkIds('Zorbas (#5) nennt Elternteil 12'),",
            "  linkIds('Personen-ID 7 fehlt, Kind #99 auch'),",
            "]));",
        ])
        mit_zwei, alt, eltern, fremd = self.lauf(code)
        self.assertEqual(mit_zwei.count('data-open="'), 2)
        self.assertIn('Person <button class="idlink"', alt)
        self.assertIn('data-open="12"', alt)
        self.assertIn('>#12</button>', alt)
        self.assertIn('Elternteil <button class="idlink"', eltern)
        self.assertEqual(fremd, "Personen-ID 7 fehlt, Kind #99 auch",
                         "wer nicht im Baum steht, bekommt keinen Knopf")

    def test_das_paar_einer_doppelung(self):
        code = "\n".join([
            "const BY_ID = new Map([[5, {}], [12, {}], [34, {}]]);",
            teil(self.s, r"function pairOf\(text, evenGone\)\{.*?\n\}"),
            "const faelle = " + json.dumps([f[0] for f in FAELLE_PAAR]) + ";",
            "console.log(JSON.stringify(faelle.map(t => pairOf(t))));",
        ])
        for (text, erwartet), ist in zip(FAELLE_PAAR, self.lauf(code)):
            with self.subTest(text=text):
                self.assertEqual(ist, erwartet)

    def test_funde_werden_nur_zum_lesen_umgeschrieben(self):
        code = "\n".join([
            teil(self.s, r"const FINDING_WORDS = \{.*?\n\};"),
            teil(self.s, r"function tidyFinding\(s\)\{.*?\n\}"),
            "console.log(JSON.stringify([",
            "  tidyFinding('Ilvi Feldkamp (#12) waere bei der Geburt erst 9 Jahre alt gewesen.'),",
            "  tidyFinding('Zorbas Quendel (#5): Lebensalter 106 Jahre (1700-1806).'),",
            "  tidyFinding(\"Ilvi Feldkamp (#12): Ereignis 'Heirat' 1690 liegt vor der Geburt 1704.\"),",
            "  tidyFinding('A (#1) und B (#2) sind dieselbe Person, zweimal erfasst - gemeinsam: C (#3).'),",
            "  tidyFinding('Xaver Fuehrtmann-Waerenbach (#7): Geschlecht nicht bestimmbar.'),",
            "]));",
        ])
        waere, spanne, zitat, strich, name = self.lauf(code)
        self.assertIn("wäre bei", waere)
        self.assertIn("(1700–1806)", spanne)
        self.assertIn("„Heirat“", zitat)
        self.assertIn("erfasst – gemeinsam", strich)
        self.assertIn("Fuehrtmann-Waerenbach", name, "ein Name wird nie umgeschrieben")
        f = teil(self.s, r"function openCheckSheet\(\)\{.*?\n\}")
        self.assertIn("pairOf(c.text)", f, "gelesen wird der Satz, wie er gespeichert ist")
        self.assertIn("findingHTML(c)", f)

    def test_die_zahl_am_knopf_zaehlt_was_auf_eine_entscheidung_wartet(self):
        knopf = teil(self.s, r"function updateCheckButton\(\)\{.*?\n\}")
        self.assertIn("openDeathFindings().length + openPairFindings().length", knopf)
        code = "\n".join([
            "const BY_ID = new Map([[5, {}], [12, {name: 'A'}], [34, {name: 'A'}]]);",
            "const PRUEFUNG = {doppelt: {}};",
            teil(self.s, r"const pairKey = pair => [^\n]*;"),
            teil(self.s, r"function pairPrint\(pair\)\{.*?\n\}"),
            teil(self.s, r"function pairConfirmed\(pair\)\{.*?\n\}"),
            teil(self.s, r"function pairOf\(text, evenGone\)\{.*?\n\}"),
            teil(self.s, r"function openPairFindings\(\)\{.*?\n\}"),
            "const reportChecks = () => DATA.checks;",
            "const DATA = {checks: " + json.dumps([{"text": f[0]} for f in FAELLE_PAAR]) + "};",
            "var EDIT = null; const out = [openPairFindings().length];",
            "EDIT = {}; out.push(openPairFindings().length);",
            "PRUEFUNG.doppelt['12:34'] = {print: pairPrint([12, 34])};",
            "out.push(openPairFindings().length);",
            "console.log(JSON.stringify(out));",
        ])
        self.assertEqual(self.lauf(code), [0, 4, 0],
                         "nur im Programm, und nur solange niemand entschieden hat")

    def test_neu_zeichnen_ersetzt_nur_den_inhalt(self):
        f = teil(self.s, r"function openCheckSheet\(\)\{.*?\n\}")
        self.assertIn('was.querySelector(".sheet-body").innerHTML = inner; return;', f,
                      "kein Abbau und Neuaufbau - das spielte bei jedem Klick die Einblendung ab")
        self.assertLess(f.index("innerHTML = inner; return;"), f.index("closeSheet()"))

    def test_das_datum_ist_das_der_uhr_an_der_wand(self):
        self.assertNotIn(".toISOString()", self.s,
                         "UTC: nach Mitternacht stand noch das Datum von gestern da")
        code = "\n".join([
            teil(self.s, r"function localStamp\(\)\{.*?\n\}"),
            teil(self.s, r"function todayISO\(\)\{[^\n]*\}"),
            "const d = new Date(), p = n => String(n).padStart(2, '0');",
            "console.log(JSON.stringify([todayISO(),",
            "  d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()), localStamp().length]));",
        ])
        ist, soll, laenge = self.lauf(code)
        self.assertEqual(ist, soll)
        self.assertEqual(laenge, 19)

    def test_text_im_blatt_ist_ein_satz_und_keine_leiste(self):
        regel = teil(self.s, r"\.sheet \.legend\{[^}]*\}")
        for noetig in ("display:block", "text-transform:none", "letter-spacing:normal", "font-family:inherit"):
            self.assertIn(noetig, regel, "sonst erbt der Text die Leiste unter dem Diagramm")

    def test_der_knopf_steht_im_bericht(self):
        f = teil(self.s, r"function openCheckSheet\(\)\{.*?\n\}")
        self.assertIn("pairOf(c.text)", f)
        self.assertIn("Beide im Stammbaum zeigen", f)

    def test_beide_werden_markiert_ohne_den_baum_umzubauen(self):
        self.assertIn('spotlight.includes(id) ? " spot"',
                      teil(self.s, r"function boxHTML\(id, x, y, classes, tag\)\{.*?\n\}"))
        show = teil(self.s, r"function showPair\(ids, asPair\)\{.*?\n\}")
        for verboten in ("setMode", "centre =", "renderTree", "view.scale", "view.x"):
            self.assertNotIn(verboten, show, "markieren darf den Baum nicht verschieben")
        self.assertNotIn("fitSpot", self.s)
        self.assertIn('id="spotbar"', self.s)
        self.assertIn('id="spotarrows"', self.s)

    def test_pfeile_zeigen_wohin_und_verschieben_nur(self):
        self.assertIn("updateSpotArrows()", teil(self.s, r"function paint\(\)\{.*?\n\}"))
        go = teil(self.s, r"function goToSpot\(id\)\{.*?\n\}")
        self.assertNotIn("view.scale =", go, "nur schieben, nicht zoomen")
        bar = teil(self.s, r"function renderSpotbar\(\)\{.*?\n\}")
        self.assertIn('data-spot="alle"', bar, "nicht im Bild: Knopf, keine Automatik")

    def test_zusammenfuehren_nur_mit_zweitem_klick(self):
        merge = teil(self.s, r"function renderMerge\(\)\{.*?\n\}")
        self.assertIn('data-merge-ask="1"', merge)
        self.assertIn("Ja, zusammenführen", merge)
        self.assertIn("open ? ", merge, "offene Widersprüche sperren den Knopf")
        self.assertIn('data-merge-pick="${p.id}"',
                      teil(self.s, r"function sheetHTML\(p\)\{.*?\n\}"))
        f = teil(self.s, r"function openCheckSheet\(\)\{.*?\n\}")
        self.assertIn("mergedHTML()", f)
        self.assertIn("data-merge=", f)
        self.assertIn('askButton("merge-undo|"', teil(self.s, r"function mergedHTML\(\)\{.*?\n\}"))

    def test_todesfunde_nennen_beide_nummern(self):
        self.assertIn('" (#" + p.id + ")"',
                      teil(self.s, r"function deathCheck\(parentId, childId\)\{.*?\n\}"))
        self.assertIn("linkIds(esc(f.text))",
                      teil(self.s, r"function deathRowHTML\(f\)\{.*?\n\}"))


class TestBestaetigung(unittest.TestCase):
    """A suspected double entry can be confirmed as two people - two uncles
    born the same year under the same name do exist - but only with a second
    click, and it can be taken back."""

    lauf = TestSeite.lauf

    def setUp(self):
        self.s = vorlage()

    def test_erst_fragen_dann_speichern(self):
        f = teil(self.s, r"function openCheckSheet\(\)\{.*?\n\}")
        self.assertIn('askButton("paar|"', f)
        self.assertIn("data-pair-ok=", f)
        ask = teil(self.s, r"function askButton\(value, label, doAttr, text\)\{.*?\n\}")
        self.assertIn('data-ask="${value}"', ask, "der erste Klick fragt nur")
        self.assertIn("Ja, bestätigen", ask)
        self.assertIn('data-ask=""', ask, "und laesst sich abbrechen")
        tod = teil(self.s, r"function deathRowHTML\(f\)\{.*?\n\}")
        self.assertIn('askButton("geprueft|"', tod)
        self.assertNotIn('data-decide="geprueft|${f.key}">', tod)

    def test_geprueft_steht_unten_und_ist_umkehrbar(self):
        f = teil(self.s, r"function openCheckSheet\(\)\{.*?\n\}")
        self.assertIn("+ confirmed + merged;", f)
        self.assertIn("pairConfirmed(p)", f, "bestaetigte Paare verlassen die offene Liste")
        geprueft = teil(self.s, r"function confirmedHTML\(\)\{.*?\n\}")
        self.assertIn("Abgehakt ·", geprueft)
        self.assertIn("data-pair-undo=", geprueft)
        self.assertIn('f.decided === "geprueft"', geprueft)

    def test_paar_schluessel_und_fingerabdruck(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node nicht gefunden")
        code = "\n".join([
            "const BY_ID = new Map([[3, {name: 'A', birth: {year: 1704}, parents: [2, 1]}],"
            " [6, {name: 'A', birth: {year: 1704}, parents: [1]}]]);",
            "const EDIT = {};",
            "const PRUEFUNG = {doppelt: {}};",
            teil(self.s, r"const pairKey = pair => [^\n]*;"),
            teil(self.s, r"function pairPrint\(pair\)\{.*?\n\}"),
            teil(self.s, r"function pairConfirmed\(pair\)\{.*?\n\}"),
            "const out = [pairKey([6, 3]), pairPrint([6, 3]) === pairPrint([3, 6]), pairConfirmed([3, 6])];",
            "PRUEFUNG.doppelt['3:6'] = {print: pairPrint([3, 6])};",
            "out.push(pairConfirmed([6, 3]));",
            "BY_ID.get(6).birth = {year: 1705};",
            "out.push(pairConfirmed([3, 6]));",
            "console.log(JSON.stringify(out));",
        ])
        lauf = subprocess.run([node, "-e", code], capture_output=True, text=True)
        self.assertEqual(lauf.returncode, 0, lauf.stderr)
        self.assertEqual(json.loads(lauf.stdout), ["3:6", True, False, True, False],
                         "eine geaenderte Geburt fragt wieder")

    def test_datei_behaelt_bestaetigte_paare(self):
        import sys
        sys.path.insert(0, HIER)
        import pruefung
        sauber = pruefung.bereinigen({"doppelt": {
            "6:3": {"print": "p", "am": "2026-09-14T10:00"},
            "4:4": {"print": "p"}, "x:1": {"print": "p"}, "7:8": {"print": 1}}})
        self.assertEqual(sauber["doppelt"], {"3:6": {"print": "p", "am": "2026-09-14"}})
        self.assertEqual(pruefung.leer()["doppelt"], {})

    def test_datei_behaelt_abgehakte_hinweise(self):
        import sys
        sys.path.insert(0, HIER)
        import pruefung
        sauber = pruefung.bereinigen({"abgehakt": {
            "1a2b": {"am": "2026-10-25T10:00"}, "../x": {"am": "2026-10-25"}, "c3": "nein"}})
        self.assertEqual(sauber["abgehakt"], {"1a2b": {"am": "2026-10-25"}})
        self.assertEqual(pruefung.leer()["abgehakt"], {})

    def test_jeder_hinweis_laesst_sich_abhaken(self):
        f = teil(self.s, r"function openCheckSheet\(\)\{.*?\n\}")
        self.assertIn('data-note-ok="', f)
        self.assertIn("noteTicked(c)", f)
        unten = teil(self.s, r"function confirmedHTML\(\)\{.*?\n\}")
        self.assertIn('data-fold="abgehakt"', unten, "zugeklappt, jederzeit aufzuklappen")
        self.assertIn("data-note-undo", unten)
        code = "\n".join([
            teil(self.s, r"function noteKey\(text\)\{.*?\n\}"),
            "console.log(JSON.stringify([noteKey('Satz A'), noteKey('Satz A'), noteKey('Satz B')]));",
        ])
        a, a2, b = self.lauf(code)
        self.assertEqual(a, a2)
        self.assertNotEqual(a, b)
        self.assertRegex(a, r"^[0-9a-z]{1,16}$", "passt zu pruefung.bereinigen")

    def test_fehlt_einer_kommt_der_ganze_baum_von_selbst(self):
        show = teil(self.s, r"function showPair\(ids, asPair\)\{.*?\n\}")
        self.assertIn("showWholeTree()", show)

    def test_gleich_ist_was_gleich_aussieht(self):
        code = "\n".join([
            "const MONTHS = ['', 'Januar', 'Februar', 'März'];",
            teil(self.s, r"const emptyVal = .*?;\n"),
            teil(self.s, r"const stableJSON = .*?;\n"),
            teil(self.s, r"function dateText\(d\)\{.*?\n\}"),
            teil(self.s, r"function fullEvent\(d\)\{.*?\n\}"),
            teil(self.s, r"function shownText\(f, v\)\{.*?\n\}"),
            teil(self.s, r"const UNSEEN = [^\n]*;"),
            teil(self.s, r"function mergeWords\(f, v\)\{.*?\n\}"),
            "const geb = {feld: 'birth'}, bio = {feld: 'bio'};",
            "console.log(JSON.stringify([",
            "  mergeWords(bio, 'Bauer in Ober\u00addorf') === mergeWords(bio, 'Bauer in Oberdorf'),",
            "  mergeWords(bio, 'Mu\u0308hle  am\\nBach') === mergeWords(bio, 'Mühle am Bach'),",
            "  mergeWords(geb, {year: 1704, place: 'Oberdorf', src: 'x'}) === mergeWords(geb, {year: 1704, place: 'Oberdorf'}),",
            "  mergeWords(geb, {year: 1704, note: 'getauft'}) === mergeWords(geb, {year: 1704}),",
            "  shownText(geb, {year: 1704, note: 'getauft'}),",
            "  shownText(geb, {note: 'getauft'}),",
            "]));",
        ])
        weich, zusammengesetzt, versteckt, bemerkung, mit, nur = self.lauf(code)
        self.assertTrue(weich, "weiches Trennzeichen aus der PDF zaehlt nicht")
        self.assertTrue(zusammengesetzt, "ü aus zwei Zeichen ist ü")
        self.assertTrue(versteckt, "was nicht angezeigt wird, macht keinen Widerspruch")
        self.assertFalse(bemerkung, "eine abweichende Bemerkung ist ein echter Unterschied ...")
        self.assertEqual(mit, "1704 · getauft", "... und steht deshalb sichtbar in der Tabelle")
        self.assertEqual(nur, "getauft")

    def test_sammelknoepfe_entscheiden_alle_widersprueche(self):
        merge = teil(self.s, r"function renderMerge\(\)\{.*?\n\}")
        for wert in ("behalten", "entfernt", "beide"):
            self.assertIn('"' + wert + '", "Alles', merge)
        self.assertIn("data-merge-all", merge)


class TestVeralteteBefunde(unittest.TestCase):
    """Issue 9: the findings are a snapshot of the import, the tree moves on."""

    def setUp(self):
        self.s = vorlage()

    lauf = TestSeite.lauf

    def kopf(self, korb="[]"):
        s = self.s
        return "\n".join([
            "const esc = x => String(x);",
            "const MF = (p, m, w, u) => p.sex === 'w' ? w : p.sex === 'm' ? m : (u || m + '/' + w);",
            "const BY_ID = new Map([",
            "  [5, {sex: 'm', spouses: [12], children: [], parents: []}],",
            "  [7, {sex: 'w', spouses: [], children: [12, 34], parents: []}],",
            "  [12, {name: 'Ilvi', parents: [7], spouses: [5], children: []}],",
            "  [34, {name: 'Ilvi', parents: [7], spouses: [], children: []}],",
            "]);",
            "var EDIT = {}; var PAPIERKORB = {eintraege: " + korb + "};",
            teil(s, r"const pairKey = pair => [^\n]*;"),
            teil(s, r"function pairOf\(text, evenGone\)\{.*?\n\}"),
            teil(s, r"const namedIn = text => [^\n]*;"),
            teil(s, r"function whereGone\(id\)\{.*?\n\}"),
            teil(s, r"function reportChecks\(\)\{.*?\n\}"),
            teil(s, r"function kinWords\(text\)\{.*?\n\}"),
            teil(s, r"function linkIds\(s, finding\)\{.*?\n\}"),
            teil(s, r"const pairGone = c => \{.*?\n\};"),
            teil(s, r"function goneLine\(c\)\{.*?\n\}"),
            teil(s, r"const shownOf = c => [^\n]*\n[^\n]*;"),
        ])

    def test_eine_verschwundene_nummer_sagt_wohin(self):
        korb = '[{"entfernt": 66, "behalten": 34}]'
        code = "\n".join([self.kopf(korb),
            "const satz = 'Ilvi (#12, *1704) und Ilvi (#66, *1704) sind dieselbe Person, zweimal erfasst.';",
            "const weg = 'Ilvi (#12, *1704) und Ilvi (#77, *1704) sind dieselbe Person, zweimal erfasst.';",
            "console.log(JSON.stringify([linkIds(satz, true), linkIds(weg, true),",
            "  linkIds('Kind #99 fehlt', true), pairGone({text: satz}), goneLine({text: satz}),",
            "  goneLine({text: weg}), shownOf({text: satz})]));",
        ])
        verschmolzen, geloescht, fremd, erledigt, zeile, zeile2, zeigen = self.lauf(code)
        self.assertIn('zusammengeführt in <button class="idlink" data-open="34"', verschmolzen)
        self.assertIn("#77 <span class=\"idgone\">– gibt es nicht mehr", geloescht)
        self.assertEqual(fremd, "Kind #99 fehlt", "eine Nummer, die nie ein Eintrag war, bleibt Text")
        self.assertTrue(erledigt)
        self.assertEqual(zeile, "#66 gibt es nicht mehr – zusammengeführt in #34")
        self.assertEqual(zeile2, "#77 gibt es nicht mehr")
        self.assertEqual(zeigen, [12, 34])

    def test_ein_paar_wird_nur_einmal_gemeldet(self):
        checks = [
            {"text": "Zorbas (#5) ist mit Ilvi (#12) und mit Ilvi (#34) verheiratet - das ist "
                     "vermutlich derselbe Mensch, doppelt erfasst."},
            {"text": "Ilvi (#12, *1704) und Ilvi (#34, *1704) sind dieselbe Person, zweimal "
                     "erfasst - gemeinsam: Zorbas (#5), Mutter (#7)."},
            {"text": "Zorbas (#5): Lebensalter 106 Jahre (1700-1806)."},
        ]
        code = "\n".join([self.kopf(),
            "const DATA = {checks: " + json.dumps(checks) + "};",
            "console.log(JSON.stringify(reportChecks().map(c => c.text)));",
        ])
        ist = self.lauf(code)
        self.assertEqual(ist, [checks[1]["text"], checks[2]["text"]],
                         "der Satz von der Seite des Ehepartners faellt weg, die Reihenfolge bleibt")

    def test_gemeinsam_sagt_was_gemeinsam_ist(self):
        code = "\n".join([self.kopf(),
            "console.log(JSON.stringify([",
            "  kinWords('Ilvi (#12, *1704) und Ilvi (#34, *1704) sind dieselbe Person, zweimal erfasst "
            "- gemeinsam: Zorbas (#5), Mutter (#7, *1680).'),",
            "  kinWords('Zorbas (#5): Lebensalter 106 Jahre (1700-1806).'),",
            "]));",
        ])
        alt, anderes = self.lauf(code)
        self.assertTrue(alt.endswith("erfasst - gemeinsame Mutter: Mutter (#7, *1680); "
                                     "gemeinsamer Ehemann: Zorbas (#5)."), alt)
        self.assertEqual(anderes, "Zorbas (#5): Lebensalter 106 Jahre (1700-1806).")

    def test_jeder_befund_mit_personen_hat_einen_zeigen_knopf(self):
        f = teil(self.s, r"function openCheckSheet\(\)\{.*?\n\}")
        self.assertIn("showButton(c)", f)
        self.assertIn("pairGone(c)", f, "ein Paar mit verschwundenem Eintrag ist erledigt")
        self.assertIn("settled", teil(self.s, r"function confirmedHTML\(\)\{.*?\n\}"))
        bar = teil(self.s, r"function renderSpotbar\(\)\{.*?\n\}")
        self.assertIn("EDIT && spotPair", bar, "zusammenfuehren nur bei einem Paar")


if __name__ == "__main__":
    unittest.main()
