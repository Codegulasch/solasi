# Änderungen

🇬🇧 [English version](CHANGELOG.en.md)

## 2.12.3
- **Sicherheit, behoben:** Über den eigenen Port (Vorgabe aus) ließ sich ein Update einspielen oder zurücksetzen, obwohl das nur über Home Assistant erlaubt sein soll. Solange kein Konto angelegt war, konnte das jeder im Heimnetz. Wer den Port freigegeben hat, sollte dieses Update einspielen.

## 2.12.2
- **Behoben: Überschießen bei trägen Speichern.** Reagiert ein Speicher erst nach 10 bis 15 Sekunden auf einen Sollwert (im Video: DACH bei hoher Solarleistung), rechnete SOLASI den noch nicht gelieferten Teil bereits mit. Der Sollwert schaukelte sich hoch (z. B. 986 → 1160 W), und sobald das Gerät reagierte, floss die Leistung ins Netz (bis 800 W Einspeisung, obwohl die Last längst weg war). Weicht die gemessene Abgabe eines Speichers länger als 8 Sekunden deutlich vom Sollwert ab, zählt jetzt die Messung. In der Simulation sank die mittlere Abweichung bei 10 bis 15 s Reaktionszeit von etwa 800 W auf etwa 400 W. Schnelle Speicher verhalten sich wie bisher. Braucht den Leistungssensor des Speichers (Abgabe).

## 2.12.1
- **Leer-Erkennung am Verhalten:** Fordert SOLASI mehr als 50 W über der Solarleistung eines Speichers an, die Batterie gibt aber 20 Sekunden lang nichts ab und der Ladestand liegt höchstens 3 Punkte über der Grenze, gilt der Speicher als leer („Nur Solar“) bis zum Wiedereinstieg. So greift die Regelung auch, wenn die Entladegrenze im Gerät höher liegt, als SOLASI weiß. Bisher dauerte es 90 Sekunden bis zur Sperre.

## 2.12.0
- **Regelung bei leeren Speichern überarbeitet.** Ein Speicher an der Entladegrenze gilt jetzt als **„leer, nur Solar“**: Er gibt nur noch Solarstrom ins Haus und entlädt die Batterie erst wieder, wenn er um **„Wiedereinstieg“** Punkte über der Grenze liegt (neu unter *Akku-Grenzen & Eco*, voreingestellt 5, mindestens die Hysterese). Vorher pendelte der Speicher um die Grenze, weil die Abgabe ständig zwischen „nur Solar“ und „voll“ wechselte.
- **Behoben: Sollwert sank in 10-W-Schritten trotz Netzbezug.** Das Solar-Limit eines leeren Speichers hing an der gerade gemessenen Solarleistung. Drosselt der Speicher seinen Solareingang auf die angeforderte Abgabe, sank das Limit mit jedem Zyklus um 10 W. Jetzt zählt der **Höchstwert der letzten 60 Sekunden** und die **nachweislich abgegebene Leistung**. Liefert das Gerät alles, was gesetzt ist, tastet SOLASI in 40-W-Schritten weiter nach oben.
- Neue Anzeige **„Nur Solar: <Speicher>“** (Übersicht und Karte), damit sichtbar ist, warum gerade Netzbezug besteht.

## 2.11.1
- **Behoben: Thermostate zeigten bei tado CE im Automatikbetrieb falsche Werte.** Die `climate`-Entität meldet dort teils veraltete Ist- und Soll-Temperaturen. SOLASI nimmt jetzt die **eigenen Sensoren des Geräts**: Temperatur, Ziel, Heizung in %, Fenster und Verbindung. Sie werden **automatisch** über den Namen des Raums gefunden; ein Raum gilt als „heizt“, wenn die Heizleistung über 0 % liegt. In *Wärme → Einrichten* kannst du je Raum Temperatur-, Ziel-, Ventil- und Fenster-Sensor auch von Hand festlegen (hat Vorrang).

## 2.11.0
- **Brennstoffpreise** (neu, *Wärme → Einrichten*): Eine Preisliste für alles, was du verheizt (Öl €/l, Gas €/m³, Pellets €/kg, Strom und Fernwärme €/kWh). Jeder Eintrag gilt **ab seinem Datum**, damit alte Monate in der Statistik zum damaligen Preis gerechnet werden. Der jüngste Preis gewinnt, egal ob aus einer **Lieferung**, der **Liste** oder einer **Live-Quelle**. Die Live-Quelle ist eine Entität aus Home Assistant (z. B. ein REST-Sensor von einem Preisportal) mit Faktor, etwa 0,01 bei „€ je 100 l“; SOLASI merkt sich den Wert je Tag. Der Preis je Erzeuger entfällt dafür; bisherige Werte bleiben als Rückfall erhalten.
- **Leistungsstufen für den Pelletofen:** Nenne die Entität, die die aktuelle Stufe liefert (Zahl 1 bis 5, auch „P3“ oder „3“). SOLASI rechnet den Verbrauch je Stufe linear zwischen Stufe 1 (z. B. 0,85 kg/h) und der höchsten Stufe (z. B. 2,7 kg/h) und zählt so den Verbrauch während der Laufzeit genauer. Die Abweichung zu deinen Messungen gleicht ein Korrekturfaktor aus.
- **Durchsatz einfacher bestimmen:** (1) Feuerungsleistung vom Typenschild eintragen, ein Knopf rechnet daraus l/h bzw. kg/h. (2) Der Durchsatz **kalibriert sich jetzt auch an Tank-Ablesungen**, nicht nur an Volltank-Lieferungen: aus den beiden jüngsten bekannten Tankständen und der Laufzeit dazwischen. Messungen unter 3 % des Tankinhalts werden ignoriert, damit Ablesefehler nichts verfälschen.
- Kosten je Tag nutzen den an diesem Tag gültigen Preis (Heute, Monat, Jahr, Statistik).

## 2.10.1
- **Behoben: Menüpunkt „Wärme“ verschwand nach dem Neuladen der Seite.** Beim Start wurde das Menü gebaut, bevor die Einstellungen geladen waren, und kannte Wärme deshalb noch nicht; erst ein Aus- und Einschalten holte es zurück. Das Menü baut sich jetzt neu auf, sobald die Einstellungen da sind (auch nach Import und „Verwerfen“), und behält dabei die markierte Seite. Die Ursache in 2.9.1 war nur ein Teil des Problems.

## 2.10.0
- **Wärme neu gestaltet.** *Wärme → Räume* beginnt mit einem Blick aufs ganze Haus: Haus-Ø im Ring, ein Satz zum Zustand, Außentemperatur, ob der Erzeuger läuft und wie lange der Tank reicht. Darunter der Haus-Modus und die **Raumkarte als Wärmebild**: jede Kachel ist nach ihrer Temperatur eingefärbt (kalt blau, warm orange) und zeigt Heizen, offenes Fenster und Boost. Bei Räumen mit **Etage** (neues Feld unter *Einrichten*) gibt es einen Etagen-Umschalter. Tageswerte (Verbrauch, Laufzeit, Tank) und der **Verlauf der letzten 24 Stunden** (Haus-Ø, Außen, Erzeuger läuft) stehen darunter.
- **Raum-Blatt:** Ein Tipp auf eine Kachel öffnet Soll-Regler, Auto/Boost/Aus und den 24-Stunden-Verlauf (Ist, Soll, Heizphasen). Neu: die **Aufheizzeit** – SOLASI misst bei jedem Heizlauf, wie viele Minuten der Raum für +1 °C braucht, und zeigt, wie lange es noch bis zum Soll dauert.
- **Statistik → Reiter „Wärme“** (statt eigener Menüpunkt): Energie, Kosten, **Heizgradtage und Effizienz (kWh je Heizgradtag)** mit Vorjahr, die **Heizkennlinie** des Hauses (Tagesverbrauch über Außentemperatur, mit Ausgleichsgerade und Hochrechnung „bei 0 °C brauchst du etwa …“), eine **Heatmap „Wann läuft der Erzeuger?“** (14 Tage × Uhrzeit), die Rangliste der Räume nach Heizzeit sowie Strom und Wärme zusammen pro Monat.
- **Übersicht:** Zwei neue Kacheln hinter Solar, Haus, Speicher und Netz: **Heizung** (Leistung, läuft/aus, kWh heute) und **Heizöl** (Liter heute, Tankstand, Reichweite). Ein Tipp öffnet die Seite. Ohne Erzeuger erscheinen sie nicht; ausblenden geht wie bei den anderen Kacheln unter *Anordnung*.
- Der Energiefluss bleibt ein reiner Stromfluss.

## 2.9.1
- **Behoben: Menüpunkt „Wärme“ verschwand.** Die Schalter unter *Einrichtung → Funktionen* galten nur bis zum nächsten Neuladen, weil sie auf „Speichern“ warteten. Sie werden jetzt **sofort gespeichert** (Wärme, Stromfresser usw. bleiben, wie du sie eingestellt hast).

## 2.9.0
- **Haus-Modus:** Auf *Wärme → Räume* steuerst du alle Räume zentral: **Automatik, Komfort, Nacht, Abwesend, Urlaub**, optional mit **Dauer** (2 Stunden bis 2 Wochen oder bis zu einem Datum) – danach springt das Haus selbst zurück auf Automatik. Dazu ein **Haus-Regler ±°C**, der alle Räume gemeinsam wärmer oder kälter stellt; Räume, die aus sind oder boosten, bleiben unberührt. Nacht = Komfort minus eine einstellbare Absenkung.
- **Wärmeerzeuger** (neu, unter *Wärme → Einrichten*): Öl, Gas, Pellets, Wärmepumpe, Fernwärme oder Strom – auch mehrere zugleich. SOLASI holt den Verbrauch aus der besten vorhandenen Quelle: **Zähler** in Home Assistant, **Leistung** über die Zeit, **Laufzeit × Durchsatz** (Leistung über einer Schwelle, Status oder Betriebsstundenzähler) oder – ganz ohne Technik – **Lieferungen plus Heizgradtage**. Der Erzeuger wird nur beobachtet, nie geschaltet.
- **Seite „Heizkessel“:** läuft / aus, Leistung, Laufzeit und Starts heute, Verbrauch in Einheit und kWh, Kessel-, Vor- und Rücklauf- und Warmwassertemperatur. Eine **Leistungskurve** der letzten 6 Stunden mit eingezeichneter Schwelle hilft, „läuft“ sauber einzustellen.
- **Seite „Heizöl“** (bei Gas „Gas“, bei Pellets „Pellets“): **Tankstand** (mehrere Tanks, geschätzt aus Lieferung oder Ablesung), **Reichweite in Tagen**, Verbrauch heute, Ø pro Tag, Monat, Jahr mit kWh und Kosten, Preis und Durchsatz. **Tankstand ablesen** und **Lieferung eintragen** (Datum, Menge, Preis, Tank danach voll). Bei jeder Volltank-Lieferung **kalibriert** sich der Durchsatz selbst.
- **Seite „Wärme-Statistik“:** Energie und Kosten je Erzeuger (Tage, bei einem Jahr Monate), Vergleich zum Vorjahr, Außentemperatur und Heizgradtage, je Raum Ø Ist, Ø Soll, Heizzeit und Verlauf. Die Aufzeichnung läuft ab dem Einschalten.
- **Einrichten:** Außentemperatur (Wetter-Entität oder Sensor), Nacht-Absenkung, Erzeuger mit Art, Läuft-Erkennung, Durchsatz, Zähler, Energie je Einheit, Preis, Tanks und Temperaturen. Heizkessel und Heizöl erscheinen erst, wenn ein passender Erzeuger angelegt ist.
- **Neu im Hintergrund:** `/api/heat/fuel`, `/api/heat/stats`, `/api/heat/power`, `/api/heat/delivery`, `/api/heat/reading`, `/api/heat/offset`. Szenen nehmen optional `until` an.

## 2.8.0
- **Neu: Wärme.** Heizkörper-Thermostate (z. B. tado) anzeigen und steuern. Pro Raum Ist- und Solltemperatur, Heizzustand, Ventilstellung und Fensterhinweis; Soll in 0,5-Schritten, **Auto / Boost / Aus**, dazu Szenen für alle Räume (**Automatik, Komfort, Abwesend, Urlaub**). Boost läuft eine einstellbare Zeit (Standard 30 Minuten) und springt danach zurück auf Auto. Einrichten unter *Wärme → Einrichten*: Räume als Vorschläge aus Home Assistant übernehmen.
- **Wärmepumpe (Anzeige):** Sensoren zuordnen (Strom, Wärmeleistung, Vor-/Rücklauf, Außen, Warmwasser); SOLASI zeigt Leistung, COP und Temperaturen. Eine Steuerung (Solar-Vorrang für die Wärmepumpe) folgt, sobald die Anbindung feststeht.
- **Funktionen wählen:** Neue Seite *Einrichtung → Funktionen*. Steuern, Netz-Laden, Stromfresser, Phasen, Überschuss, Automatik, Was-wäre-wenn und Wärme lassen sich einzeln ein- und ausblenden (Menü, Schnellwahl, Suche). Einstellungen und Daten bleiben erhalten; Stromfresser-Aufzeichnung und Wärme pausieren im Hintergrund. Wärme ist standardmäßig aus.
- **Suche & Befehle:** Heizungs-Szenen und Boost je Raum.

## 2.7.0
- **Neue Seite „Steuern“:** Die Schaltzentrale und Startseite. Betrieb **Aus / Test / Live** in einem Schalter, Modi, Energiefluss im gewohnten Design, je Speicher **Entladen sperren** (1 h, 4 h, bis morgen früh oder bis Freigabe), **Aus Netz laden** und **Pause**, dazu aufklappbare **Grenzen** (Entladegrenze, Ladegrenze, max. Entlade- und Ladeleistung) mit Reglern, die sofort gespeichert werden. Rechts: **Laufende Eingriffe** als Chips (mit ✕ zum Aufheben) und ein kompaktes **Netz-Laden**.
- **Suchen & Befehle (Strg/Cmd+K):** Aktionen (sperren, freigeben, Pause, Modus, Betrieb, Netz-Laden, Not-Aus) und Einstellungen per Tipp-Suche, z. B. „sperren 4“ oder „sicherung“. Auch über das Suchsymbol in der Kopfleiste.
- **Aufgeräumte Navigation:** Steuern, Fluss, Verlauf, Geräte, Automatik, Einrichtung, System, mit Unterseiten statt vieler Einzelpunkte. Der Energiefluss bleibt mit **Fluss** einen Tipp entfernt. Am Handy: Steuern, Fluss, Verlauf, Geräte, Mehr. Die klassische Ansicht bleibt wählbar.
- **Einrichtung › Speicher aufgeräumt:** Oben die wichtigen Einstellungen; Verbindung & Entitäten, Messwerte, Grenzen im Speicher und Umladen & Abregelung als aufklappbare Abschnitte mit Status („alles erkannt“, „2 Entitäten unbekannt“). Abschnitte öffnen sich von selbst, wenn etwas fehlt.
- **Solar zuerst (Regelung):** Reicht die Sonne eines Speichers für den Hausbedarf, deckt sie ihn direkt, und die Batterie dieses Speichers gibt nichts ab, sondern lädt. Erst der Rest kommt nach der Aufteilung (z. B. „nach Ladestand“) aus den Batterien. Behebt den Fall, dass ein fast leerer Speicher ins Haus abgibt, obwohl ein anderer gerade genug Solarstrom hat. Schaltbar unter *Regelung → Funktionen*, voreingestellt an.
- **Kleinigkeiten:** Doppelte Sperre-Anzeige in der Kopfleiste entfernt. Die Sperren-Schnittstelle versteht jetzt auch eine Dauer in Stunden.

## 2.6.1
- **Tagesverlauf: Lücken werden nachgefüllt:** SOLASI füllt leere 5-Minuten-Felder aus dem Verlauf von Home Assistant (Solar, Haus, Netz, Speicher, Ladestand). Das passiert 45 Sekunden nach dem Start (für die letzten 3 Tage) und danach stündlich. Eigene Aufzeichnungen werden nie überschrieben. Der Tooltip vermerkt „aus HA-Verlauf rekonstruiert“, das Protokoll nennt die Zahl der gefüllten Felder.
- **Lücken sichtbar:** Zeiträume ohne Daten (ab 15 Minuten) werden schraffiert und mit „keine Aufzeichnung“ beschriftet.
- **Hintergrund:** Die beim ersten Start übernommene Datei der letzten 24 Stunden war nicht lückenlos; die Karte überbrückt solche Lücken mit einer geraden Linie, deshalb fiel es dort nicht auf.

## 2.6.0
- **Stromfresser: Tagesverlauf:** Neuer Reiter neben der Rangliste. Alle Geräte liegen gestapelt übereinander (mit „Rest (nicht gemessen)“ = Haus minus Geräte), mit Datum-Navigation und Tooltip je Uhrzeit. Per Chip schaltest du auf ein einzelnes Gerät um: Fläche des Geräts, das Haus als dünne Linie (rechte Skala), Verbrauch und Kosten mit Vergleich zum 7-Tage-Schnitt, Spitze, Standby sowie Laufzeit und Zyklen.
- **Auffällig lange Läufe:** Läuft ein Gerät mit Zyklen (z. B. Kühlschrank) deutlich länger am Stück als in den letzten 7 Tagen, wird der Zeitraum rot markiert.
- **Daten:** Es werden die vorhandenen Minutenwerte der letzten 90 Tage genutzt, auch für vergangene Tage. Die bisherige Leistungskurve (10 s, 1 min, 15 min) bleibt auf der Rangliste.

## 2.5.1
- **Tagesverlauf ohne Lücken:** Die Punkte wurden nach 300 Sekunden Laufzeit gesetzt; durch den Zeitversatz der Regelzyklen fiel dabei gelegentlich ein 5-Minuten-Feld aus (senkrechte Lücken im Diagramm). Die Mittelwerte gehören jetzt fest zu den 5-Minuten-Feldern der Uhr. Einzelne fehlende Felder, auch aus dem übernommenen 24-Stunden-Verlauf, werden im Diagramm überbrückt.
- **Beta-Marke:** „Beta · lokal x.y.z“ in der Kopfzeile wird nicht mehr abgeschnitten.

## 2.5.0
- **Tagesverlauf in der Statistik:** Neuer Reiter *Tagesverlauf* im Stil der Dashboard-Karte (Solar gelb, Haus grau, aus Speichern türkis, dazu Netzbezug rot und Speicher lädt blau) mit Zeitachse 00–24 Uhr. Mit ◀ ▶, „Heute“ oder einer Datumsauswahl blätterst du durch die Tage; Maus oder Fingertipp zeigt Uhrzeit, Leistungen und Ladestand. Darunter stehen Tageskacheln mit Summen, Spitzen samt Uhrzeit, Autarkie und „Speicher leer ab“.
- **Aufzeichnung:** SOLASI speichert dafür je Tag eine kleine Datei mit 5-Minuten-Mittelwerten (400 Tage, wenige MB). Der bisherige 24-Stunden-Verlauf wird beim ersten Start übernommen. Frühere Tage lassen sich nicht rekonstruieren.
- **Wasser & Zähler:** Neuer Reiter mit dem Verbrauch pro Stunde (Balken, aus der HA-Langzeitstatistik, auch rückwirkend), Tagessumme, Vergleich mit dem 7-Tage-Schnitt und der Nachtgrundlast.
- **Leck-Überwachung:** Unter *Zähler* je Wasserzähler einschaltbar. Fließt zwischen 00 und 05 Uhr in jeder Stunde mehr als der Grenzwert (voreingestellt 5 l/h), zeigt SOLASI einen Hinweis und sendet eine Meldung (einmal pro Tag, abschaltbar unter *Meldungen → Leck-Verdacht*).

## 2.4.1
- **Update-Upload zusätzlich abgesichert:** Das Einspielen und Zurücksetzen prüft jetzt doppelt, dass die Anfrage nicht über den direkten Port kommt.
- **Tests:** Zwei Tests störten sich über gemeinsame Zustandsdateien (Auftrag, Sperren, Stopp) und konnten sporadisch fehlschlagen. Jeder Test startet jetzt sauber.

## 2.4.0
- **Lokales Update (Beta):** Unter System → *Update (Beta)* (nur im Experten-Modus) lädst du das Repo-Zip hoch, ohne es auf GitHub zu veröffentlichen. SOLASI prüft die Datei (Aufbau, Dateitypen, Syntax, Probe-Import aller Module in einem eigenen Prozess), spielt den Code in den Datenordner ein und startet neu. Den Vorgänger behält SOLASI als Rückfall.
- **Sicherheitsnetz:** Ein neues Startprogramm (`boot.py`) startet SOLASI vom lokalen Stand. Stürzt ein frisch eingespielter Stand in der ersten Minute ab, geht SOLASI sofort auf den Stand im Add-on zurück; die Oberfläche zeigt, was passiert ist. Kommt ein echtes Add-on-Update mit gleicher oder höherer Version, wird der lokale Stand verworfen.
- **Zugang:** Einspielen geht nur für den Besitzer über die Home-Assistant-Oberfläche, nicht über den direkten Port.
- **Grenzen:** `config.yaml`, Dockerfile und Python-Pakete lassen sich so nicht ändern. **Diese Version muss einmal normal installiert werden** (Startprogramm und Dockerfile ändern sich), ab dann geht es per Upload.

## 2.3.2
- **Korrektur Entladesperre:** Die Uhrzeit ließ sich nicht eingeben, weil das Feld bei jeder Aktualisierung neu gezeichnet wurde. Es bleibt jetzt erhalten.
- **Dashboard-Karte:** „Antippen öffnet SOLASI“ versucht den Add-on-Namen weiter abzurufen, wenn der Start nicht gelang, und die Seite „Dashboard-Karte“ zeigt, ob der Pfad bereit ist. Neu: Feld „Pfad zum Öffnen“ in der Karte (z. B. `/hassio/ingress/<add-on-name>`) als Ausweg.
- **Beta-Hinweis** in README, Anleitung, Oberfläche und Add-on-Beschreibung (Add-on-Stufe „experimentell“).
- **Englische Dokumentation:** README, Anleitung, Änderungen und Entwicklung gibt es jetzt auch auf Englisch.

## 2.3.1
- **Entladesperre je Speicher:** Unter Betrieb → Laden lässt sich jeder Speicher einzeln sperren, auch ohne Laden-Auftrag, bis zu einer Uhrzeit oder bis zur Freigabe. Gesperrt gibt der Speicher nichts aus der Batterie ab; was die Module gerade liefern, geht weiter ins Haus. Anzeige in der Kopfzeile und auf der Dashboard-Karte, Sperren überstehen einen Neustart.
- **Beim Laden-Auftrag:** „Währenddessen nicht entladen“ (Standard an) und „Danach halten“ (normal weiter, bis Uhrzeit oder bis zur Freigabe sperren), damit die Ladung für morgen erhalten bleibt.
- Die Leistung im Auftrag ist der Netzanteil: Die Solarleistung kommt bei Anker zusätzlich in die Batterie.

## 2.3.0
- **Laden aus dem Netz:** Neue Seite „Laden“ unter Betrieb. Ziel in %, Leistung (gesamt), Speicherauswahl und Reihenfolge einstellen, „Laden starten“ – SOLASI lädt die Speicher auch bei Netzbezug, bis das Ziel erreicht ist, und hört dann von selbst auf. Mit Schätzung (kWh, Dauer), Fortschritt je Speicher und Anzeige in der Kopfzeile und auf der Dashboard-Karte.
- **Reihenfolge festlegbar:** niedrigster Ladestand zuerst, höchster zuerst, wie in der Speicherliste oder alle gleichzeitig; Standard unter „Laden“, je Auftrag überschreibbar. Dazu eine Höchstleistung gesamt.
- **Schutz:** Die Ladeobergrenze im Speicher wird für den Auftrag angehoben und danach zurückgesetzt. Ist die Sicherung bei den Phasen eingetragen, wird die Ladeleistung so begrenzt, dass die Einspeise-Phase nicht überlastet wird. Der Auftrag endet bei Not-Aus, nach der gewählten Höchstdauer oder wenn der Ladestand 20 Minuten nicht steigt (mit Meldung).
- **Automatik:** Neue Aktion „lade die Akkus aus dem Netz“ (Ziel, Leistung, Speicher), z. B. nachts um 02:00 bis 80 %.
- Nicht dabei: Preisfenster / dynamischer Tarif – kommt, sobald du einen hast.

## 2.2.2
- **Korrektur:** SOLASI startete nach dem Update auf 2.2.1 nicht, wenn schon eine Lerndatei der Phasen-Erkennung aus 2.2.0 vorhanden war. Alte oder beschädigte Dateien werden jetzt ignoriert, die Erkennung beginnt dann neu.

## 2.2.1
- **Phasen-Anzeige:** Die Balken zeigen jetzt die Auslastung der Sicherung (grün bis 70 %, gelb darüber, rot ab deiner Warnschwelle) und schlagen nur so weit aus. Ohne eingetragene Sicherung wird mit 16 A gerechnet.
- **Phasen im Energiefluss und auf der Karte:** Unter dem Fluss steht eine Leiste mit L1–L3 (Watt, Ampere, Auslastung, ⚡ welcher Speicher auf der Phase einspeist). In Darstellung abschaltbar.
- **Einspeise-Phase je Speicher:** SOLASI lernt jetzt für jeden Speicher einzeln, auf welche Phase er einspeist, auch wenn die Speicher auf verschiedenen Phasen einspeisen. Manuell festlegbar je Speicher.
- **Sensor-Vorschläge:** Phasen werden aus mehr Namensformen erkannt (Phase A, Channel C, Kanal 3, L3, `…_phase_c_active_power`).
- **Modus-Buttons** dezenter. Der Link „So arbeitet SOLASI“ öffnet jetzt die Erklärung (gleiches gilt für andere Links im Text, z. B. in der Automatik).

## 2.2.0
- **Haus-Ansicht:** Unter Einstellungen → Darstellung lässt sich der Energiefluss als Haus in Schrägansicht anzeigen (gilt auch für die Dashboard-Karte). Das Haus trägt die erste Solaranlage auf dem Dach, weitere Anlagen stehen aufgeständert vor dem Haus; jeder Speicher ist ein Schrank mit Ladestand, das Netz ein Mast. Der Fluss läuft als gleichmäßig wandernde Punkte entlang der Wege, mit Watt-Angabe je Weg.
- **Phasen (3-phasiger Zähler):** Neue Seite unter Betrieb. Leistung, Spannung und Strom je Phase (z. B. Shelly 3EM), Schieflast, Auslastung der Sicherung mit Warnung. Der Gesamtzähler bleibt unverändert.
- **Einspeise-Phase wird erkannt:** SOLASI vergleicht die Leistungssprünge der Speicher mit den Änderungen je Phase und zeigt, auf welcher Phase eingespeist wird (mit Sicherheit in %). Manuell festlegbar, „Neu messen“ beginnt von vorn.

## 2.1.0
- **Modi sichtbar und erklärt:** Der aktive Modus steht in der Kopfzeile und als Tag auf der Dashboard-Karte. Die Übersicht zeigt die „Wirkung“ (Gibt ab bis X %, lädt bis Y %, je Speicher). Neu: „So arbeitet SOLASI“ unter Ziele mit Tabelle aller Modi und den Formeln.
- **Stromfresser:** Neue Seite unter Auswertung. Zeichnet Messsteckdosen auf (10 s / 1 min), Rangliste mit kWh, Anteil, €/Jahr, Standby und „nicht gemessen“, Filter nach Zeitraum, Uhrzeit und Wochentagen, Leistungskurve mit Vergleich zu gestern. Optional Phase je Gerät (Vorbereitung für 3-Phasen).
- **Entfernt:** Suche (Strg+K) und Demo-Modus.
- **Korrektur:** Kacheln in „Heute und Zähler“ brechen bei schmaler Breite nicht mehr mitten im Wort um.

## 2.0.1
- **Korrektur:** Auf der Übersicht überlappten sich die Kennzahlen-Kacheln mit der Karte darunter (Abstand ging verloren). Abstand ist wieder da.
- **Eigener Port wie bei PrintDock:** Ohne Konto ist der Port offen (jeder im Netzwerk gilt als Besitzer). Sobald das erste Konto existiert, verlangt er eine Anmeldung. Die Konten-Seite weist darauf hin, solange der Port offen ist.
- **Demo-Modus:** Unter Einstellungen → Ansicht (und auf der Startseite vor der Einrichtung) lässt sich SOLASI mit simulierten Werten ansehen. Solange Demo an ist, steuert SOLASI nichts.
- Suche: Antworten aus dem Protokoll zeigen jetzt die Uhrzeit korrekt an.

## 2.0.0
- **Neue Oberfläche:** Menü in Betrieb / Auswertung / System, Einstellungen als Übersicht mit Themen, Änderungsleiste mit „Verwerfen“. Energiefluss, Statistik und alle bisherigen Seiten bleiben. Unter Einstellungen → Ansicht gibt es „Klassische Ansicht“ als Weg zurück.
- **Modi und Ziele:** fünf Modi zur Schnellwahl (Ausgewogen, Autark, Akku schonen, Urlaub, Notfall) plus eigene Modi. Drei Regler (Reserve, Genauigkeit, Akku schonen) berechnen die Einzelwerte; jeder Einzelwert bleibt von Hand änderbar und wird dann als „angepasst“ markiert.
- **Speicher:** Liste links, Einstellungen je Speicher in Reitern (Verbindung, Grenzen, Leistung, Umladen, Erweitert), Aktiv/Wartung/Aus. Bis zu vier Speicher; die Aufteilung funktioniert jetzt auch mit mehr als zwei.
- **Geräte-Erkennung:** „Speicher hinzufügen“ sucht in Home Assistant nach passenden Geräten und füllt die Felder vor (oder von Hand).
- **Gesundheit:** To-do-Liste mit „Beheben“-Knöpfen, die direkt zur richtigen Einstellung springen.
- **Suche (Strg+K):** Seiten, Modi, Befehle („Reserve auf 40 %“) und Fragen, die aus dem Protokoll beantwortet werden.
- **Automatik:** Zeitpläne und Wenn-dann-Regeln (Uhrzeit, Ladestand, Netzbezug, Solarleistung → Modus wechseln oder Meldung senden) und ein Wochenbericht per Meldung.
- **Konten und eigener Port:** Konten mit Rollen (Besitzer, Mitbewohner, Nur lesen), Passwörter mit scrypt gespeichert, Sperre nach Fehlversuchen. Der direkte Zugang auf Port 8100 ist standardmäßig aus (im Add-on unter Netzwerk einen Port eintragen) und verlangt immer eine Anmeldung.
- Umladen zwischen Speichern wird im Protokoll vermerkt („A gibt ab – B lädt … W“).

## 1.7.2
- **Umladen als „durchgereicht“:** Lädt ein Speicher per AC den anderen, steht diese Leistung im gemessenen Hausverbrauch. Jetzt zeigt die Hauskachel den echten Verbrauch („+340 W Laden“), die Linie zum ladenden Speicher trägt „durchgereicht“, und die Überschrift sagt „durchgereicht, kein Mehrverbrauch“. Auch Tagesverbrauch, Vergleich mit gestern, Autarkie und die Grundlast-Lernfunktion rechnen die durchgereichte Leistung heraus (ab diesem Update). Unter 10 W wird nichts angezeigt. Abschaltbar unter *Darstellung → Energiefluss*, in der Karte mit `flow_passthrough: false`.
- **Solar gesamt im Energiefluss:** Die Linien verlassen die Kachel „Solar gesamt“ jetzt seitlich nach links und rechts und laufen von oben in die Anlagen. Das gibt ein runderes Gesamtbild.

## 1.7.1
- **Überschuss in anderen Speicher umladen:** Ist ein Speicher voll und kann ein anderer per AC laden (Schalter „Laden aus dem Netz“ an, Leistungsfluss-Option „Netz-zu-Batterie-Ladeleistung“), regelt SOLASI den vollen nicht mehr ab. Seine Solarleistung geht ins Haus, der Rest als Einspeisung ins Netz, und der andere Speicher lädt diesen Überschuss, sobald er über der Einschaltschwelle liegt. Die Überschrift lautet dann „Überschuss von HÜTTE lädt DACH mit 340 W“, im Energiefluss läuft die Linie vom Haus zum ladenden Speicher. Sind alle Speicher voll, wird wie bisher abgeregelt. Abschaltbar unter *Funktionen → Überschuss in anderen Speicher umladen*. Hinweis: Beim Umladen über Wechselrichter und Netzanschluss gehen etwa 10–15 % verloren.
- **Notstromreserve:** Neue optionale Entität je Speicher (nur lesen). SOLASI behandelt sie wie die Entladegrenze: Mindest-Ladestand ist der höchste Wert aus eigenem Minimum, Entladegrenze und Notstromreserve. Der Selbsttest zeigt sie an.
- **Leistungsgrenzen automatisch:** Hat die Leistungssteuerung die Attribute `max_charge_power` und `max_discharge_power` (Anker), liest SOLASI die Grenzen daraus, wenn keine eigene Entität eingetragen ist.

## 1.7.0
- **Speicher aktiv, in Wartung oder deaktiviert:** Neu je Speicher (*Einrichtung → Betrieb*) und als Home-Assistant-Entität „… Betrieb“ (Aktiv, Wartung, Deaktiviert). **Wartung** graut den Speicher im Energiefluss aus, SOLASI steuert, liest und prüft ihn nicht und meldet keine Fehler. **Deaktiviert** blendet ihn aus, als gäbe es ihn nicht. Beim Wechsel gibt SOLASI den Speicher an sein eigenes Regelverhalten zurück (Rückfall-Modus), beim Zurückschalten übernimmt es ihn sofort wieder. Der Selbsttest überspringt solche Speicher.
- **Automatische Wartung:** Antwortet der Ladestand eines Speichers 2 Minuten lang nicht (Entität weg, umbenannt, nicht erreichbar), geht er von selbst in Wartung, statt Fehler zu erzeugen. Kommt er zurück, läuft er nach 30 Sekunden wieder mit. Abschaltbar unter *Sicherheit*.
- **Energiefluss wächst mit der Breite:** Auf PC und Tablet wird die Zeichnung breiter und rückt die Kacheln auseinander, am Handy bleibt alles wie bisher. Neue Einstellung „Größe“ (Automatisch, Kompakt, Groß), in der Karte `flow_size`. Die Höhenbegrenzung der Zeichnung ist entfallen.
- **Farbverlauf nur hinter Überschrift und Energiefluss:** Wie in der Übersicht des Add-ons liegt der Verlauf jetzt auf einem eigenen Block, nicht mehr hinter der ganzen Karte.
- **Karte im Add-on einstellen:** *Einstellungen → Darstellung → Dashboard-Karte*: Überschrift, Zählerreihe, Tagesverlauf, Speicher, Überschuss, Hinweise, Not-Aus-Knopf und Farbverlauf ein- und ausblenden, Größe, Zähleranordnung, Akzentfarbe und Reihenfolge der Blöcke. Gilt für alle Karten. Optionen in der Karte selbst gehen vor; der Karteneditor speichert nur noch Werte, die vom Standard abweichen.
- **Vergleich mit gestern:** In den Heute-Kacheln (Tagesverbrauch, Solar, Netzbezug, Aus Speichern und eigene Zähler) steht eine Zeile wie „gestern 5,8 kWh · ▲ 12 %“. Verglichen wird standardmäßig mit gestern **bis zur gleichen Uhrzeit** (SOLASI merkt sich dafür Stundenstände), bis diese vorliegen mit dem ganzen Tag. Mehr Solar ist grün, mehr Netzbezug rot, der Rest neutral. Einstellbar unter *Zähler* (Gleiche Uhrzeit, Ganzer Tag, Aus), in der Karte mit `meters_compare`.

## 1.6.0
- **Grenzen in den Speicher schreiben:** Neu je Speicher (*Einrichtung*): „Eigener Mindest-Ladestand“, „Eigener Höchst-Ladestand“ (leer = globaler Wert) und der Schalter „Grenzen in den Speicher schreiben“. Ist er an, schreibt SOLASI den Mindest-Ladestand in die Entladegrenze und den Höchst-Ladestand in die Ladeobergrenze des Speichers und setzt sie zurück, wenn sie sich ändern (auch durch die Anker-App), höchstens alle 5 Minuten. Werte werden an Minimum, Maximum und Schrittweite der Entität angepasst; was geändert wurde, steht im Protokoll. Im Testmodus wird nur protokolliert, beobachtete Speicher werden nie beschrieben. Der Selbsttest zeigt Soll und Ist.
- **Energiefluss mit Gesamt-Solar oben:** Bei zwei Anlagen steht oben in der Mitte die Solarleistung aller Anlagen, die sich auf die beiden Solar-Kacheln verteilt.
- **Energiefluss einstellbar:** *Einstellungen → Darstellung → Energiefluss*: Vorlage (Gesamt-Solar oben, Paare, Kompakt), Kacheln einzeln ein- und ausblenden (Solar gesamt, Solar je Anlage, Speicher, Netz, Haus), Netz in der Mitte oder neben dem Haus, Reihenfolge der Anlagen. Die Karte übernimmt das; mit den Optionen `flow_layout`, `flow_hide`, `flow_grid_pos` und `flow_order` (oder im Karteneditor) lässt es sich je Karte überschreiben. Bei mehr als zwei Anlagen gelten Reihenfolge sowie Netz und Haus.

## 1.5.1
- **Farbverlauf in der Dashboard-Karte:** Die Karte hat jetzt denselben sanften Verlauf wie die Übersicht im Add-on (Akzentfarbe oben links, läuft in die Kartenfarbe aus). Er folgt der Karten-Option `accent` und passt sich Hell- und Dunkelmodus an. Mit `gradient: false` (oder im Editor „Farbverlauf im Hintergrund“) bleibt die Karte einfarbig.

## 1.5.0
- **Überschrift zeigt, was wirklich fließt:** Bisher stand dort bei Flüssen unter 5 W der Sollwert („Die Speicher versorgen dein Haus mit 339 W“), obwohl das Netz das Haus versorgte. Jetzt kommt der Text aus den echten Flüssen. „Überschuss lädt …“ steht nur noch, wenn wirklich nichts aus dem Netz kommt; sonst „Solar lädt den Speicher mit 80 W“ und „Haus bezieht 511 W aus dem Netz“.
- **Speicher-Kacheln:** Statt zweimal derselben Wattzahl zeigt die Kachel „lädt“ oder „entlädt“, bei Ruhe „bereit“, bei vollem Speicher „voll“.
- **Entladegrenze und Ladeobergrenze:** Neue optionale Entitäten je Speicher (*Einrichtung*). SOLASI richtet sich nach der Entladegrenze des Speichers (der höhere Wert aus Entladegrenze und eigenem Mindest-Ladestand) und sieht den Speicher ab der Ladeobergrenze als voll. Der Selbsttest zeigt die wirksamen Werte.
- **Speicher, der nichts liefert:** Gibt ein Speicher trotz Anforderung etwa 90 Sekunden nichts ab (zum Beispiel an einer Grenze im Gerät), bekommt er vorerst keinen Anteil, die Kachel zeigt „Grenze“, und der andere Speicher übernimmt.
- **Aus Speichern heute:** Neue Kachel in der Heute-Reihe (bei „Solarertrag, Netzbezug und Speicher heute dazu“), mit der geladenen Menge darunter, antippbar für den Verlauf. Das Tagesdiagramm in der Statistik hat eine Reihe „Aus Speichern“.
- **Menü am Handy:** Die Schnellleiste steht jetzt oben (mit Statistik) und öffnet „Mehr“ von oben. Unten verschwand sie bei manchen Geräten hinter der Browserleiste.
- **README** ist jetzt rein für Anwender geschrieben, mit häufigen Fragen. Technisches steht in DEVELOPMENT.md.

## 1.4.1
- **Energiefluss bei zwei Anlagen:** Jede Solaranlage steht jetzt mit ihrem eigenen Speicher als Paar da (HÜTTE links, DACH rechts, Netz und Haus in der Mitte). Je Anlage gibt es drei Linien: Solar → eigener Speicher (Ladeleistung), Solar → Haus und Speicher → Haus. Vorher gab es nur eine Sammellinie „Solar → Speicher“, die immer beim ersten Speicher endete.
## 1.4.0
- **Gesamt-Ladestand nach Kapazität:** Der „mittlere Ladestand“ ist jetzt nach der nutzbaren Kapazität der Speicher gewichtet (bisher einfacher Durchschnitt) und steht zusätzlich in kWh („6,2 von 15 kWh“). Die Kapazität trägst du je Speicher unter *Einrichtung* ein (zum Beispiel 5 und 10). Vorher stand sie nur im Experten-Modus.
- **Energiefluss mit zwei Anlagen:** Bei zwei Speichern zeigt der Energiefluss jede Solaranlage und jeden Speicher als eigene Kachel, mit Leistung, Ladestand und kWh. Das Design bleibt unverändert. Mit nur einem Speicher sieht alles aus wie bisher.
- **Verlauf:** Eine zusätzliche Fläche „aus Speichern“ zeigt, wann die Akkus ans Haus abgegeben haben (gilt für Add-on und Karte; der Verlauf füllt sich ab jetzt, ältere Punkte haben keinen Speicherwert).
- **Speicherliste und Karte:** Ladestand je Speicher auch in kWh.
- **Nur beobachten:** Neue Option je Speicher. SOLASI liest Ladestand und Leistung und zeigt sie an, schreibt aber nichts auf den Speicher und rechnet ihn nicht in den eigenen Sollwert ein. Gedacht für Speicher, die ihre Hersteller-App selbst regelt (zum Beispiel Anker mit Smart Meter und Nullexport).
## 1.3.5
- **Zwei Speicher mit unterschiedlichen Grenzen:** SOLASI beachtet jetzt das Maximum der Leistungs-Entität (z. B. 800 W bei der Anker Solix 4). Früher forderte es bei höherer eingestellter Entladeleistung (z. B. 1250 W) vom ersten Speicher mehr, als er annimmt, und verteilte den Rest nicht auf den zweiten.
## 1.3.4
- **Springen, dritte Runde:** Die Karte behält jetzt ihr `ha-card`-Element dauerhaft und tauscht nur den Inhalt, sodass die Karte nie für ein Bild leer steht. Zusätzlich hält der Kartenrahmen seine Mindesthöhe.
- **Versionshinweis:** Ist die Kartendatei im Browser oder in der App älter als das Add-on (zwischengespeichert), zeigt die Karte einen Hinweis „Karte veraltet – Seite neu laden“.
- **Sprung-Diagnose** der Karte (Option `debug: true`) zeigt Version und letzte Ereignisse.
## 1.3.3
- **Springen behoben (Dashboard):** Aus einer Bildschirmaufnahme ließ sich die Ursache eingrenzen: Die Seite wurde für einen Moment kürzer, der Browser kappte die Scrollposition und die Ansicht sprang in einem Bild nach oben. Jetzt gibt es zwei Absicherungen. Die Karte merkt sich ihre Höhe je Fensterbreite schon vor dem ersten Zeichnen und fällt nicht mehr zusammen, auch nicht, wenn Home Assistant sie neu erzeugt oder der Sensor kurz „nicht verfügbar“ meldet (dann bleibt der letzte Stand abgeblendet stehen). Ein **Scroll-Wächter** holt die alte Position zurück, falls die Seite ohne Eingabe nach oben springt und dabei am unteren Ende landet.
## 1.3.2
- **Statistik je Kachel:** Antippen einer Kachel in der Übersicht öffnet eine eigene Seite mit Verlauf (7, 30 oder 90 Tage), Summe, Durchschnitt und höchstem Tag. Zähler holen die Tageswerte aus der Langzeitstatistik von Home Assistant, ersatzweise aus dem Recorder-Verlauf; Wasser steht in Litern. Tagesverbrauch, Solarertrag und Netzbezug nutzen die SOLASI-Statistik.
- **Karte:** Antippen einer Zählerkachel öffnet Verlauf und Statistik des Zählers in Home Assistant, alle anderen Kacheln öffnen weiter SOLASI.
- **Gegen das Springen:** jeder Block der Übersicht wird nie niedriger als zuvor (bei gleicher Breite), sodass die Seite nicht schrumpft und der Browser die Scrollposition nicht verschiebt. Die Karte meldet Home Assistant ihre echte Höhe (`getCardSize`), damit das Dashboard-Layout nicht nachträglich nachrückt.
- **Sprung-Diagnose:** unter *Einstellungen → Darstellung* einschaltbar. Blendet unten links ein, wenn die Seite ohne Eingabe nach oben springt oder sich Elemente verschieben, und nennt die Ursache. Gedacht, um einen hartnäckigen Sprung gezielt zu finden.
## 1.3.1
- **Zählerkacheln anordnen:** unter *Betrieb → Zähler → Reihenfolge der Kacheln* (Tagesverbrauch, jeder Zähler, Solarertrag, Netzbezug). In der Karte gilt dieselbe Reihenfolge, oder eine eigene mit `meters_order` (im Editor mit Pfeilen). Steht der Tagesverbrauch ganz oben, bleibt er die große Kachel.
## 1.3.0
- **Blöcke anordnen:** *Einstellungen → Darstellung → Anordnung* legt die Reihenfolge der Blöcke in **Übersicht** und **Statistik** fest (Pfeile, Haken zum Ausblenden, „Standard wiederherstellen“). Die Anordnung wird im Add-on gespeichert und gilt auf allen Geräten.
- **Dashboard-Karte:** neue Option `order` und im visuellen Editor Pfeile zum Verschieben der Blöcke. Bestehende Karten sehen unverändert aus; `show_*` blendet weiter aus.
- **Wasser in Litern:** der Verbrauch heute aller Wasserzähler (m³) wird als „+180 l heute“ angezeigt, in Add-on und Karte. Der Zählerstand bleibt in m³.
- **Kein Springen mehr:** die Übersicht baute bisher alle 2 Sekunden alles neu auf, dabei sprang die Seite beim Scrollen, und geöffnete *Technische Details* klappten wieder zu. Jetzt werden nur geänderte Blöcke aktualisiert, die Scrollposition wird bei Höhenänderungen ausgeglichen, und während des Scrollens wird nicht neu gezeichnet. Die Karte hält ihre Höhe (auch beim Laden) und zeichnet nur bei geändertem Inhalt.

## 1.2.2
- **Zählerreihe in Übersicht und Dashboard-Karte:** eine eigene Reihe ganz oben, getrennt vom Energiefluss. Sie zeigt den **Tagesverbrauch** (Haus heute) und beliebige **Zähler** aus Home Assistant, zum Beispiel Zählerstand Strom oder Wasserzähler.
  Bei jedem Zähler lässt sich der **Verbrauch heute** einblenden („+0,18 m³ heute“). SOLASI merkt sich dafür den Stand zu Beginn des Tages. Optional kommen Solarertrag und Netzbezug heute dazu.
- **Neue Seite *Betrieb → Zähler*:** Sensor, Name, Symbol und Farbe je Zähler, bis zu acht Zähler, mit Vorschau.
- **Karte:** neue Optionen `show_meters` und `meters_layout` (große Kachel links oder alle gleich groß), auch im visuellen Editor.
- Die Zählerreihe passt sich der Breite an: in schmalen Karten stehen die Kacheln untereinander.
- Mehr Abstand zwischen Zählerreihe und Energiefluss.
## 1.2.1
- **Neue Energiefluss-Grafik** in der Übersicht und in der Dashboard-Karte, beide aus demselben Code und deshalb gleich: Kacheln mit eigenen Symbolen (Sonne, Akku mit Ladestand, Haus, Netzmast), weiche Kurven statt Winkeln, wandernde Punkte in Flussrichtung und Linien, die mit der Leistung dicker werden.
- **Verlauf der letzten 24 Stunden** (Solar als Fläche, Haus als Linie, aktueller Wert als Punkt) in der Übersicht und in der Karte. Die Zeitachse nutzt jetzt echte Uhrzeiten.
- **Überschrift aus dem Energiefluss:** z. B. „Solar versorgt dein Haus und lädt den Speicher“ statt nur nach dem Sollwert.
- **Speicher-Karte** in Klartext („80 % geladen · gibt 270 W ab“, „Extern gesteuert“). Die Rohwerte stehen unter *Technische Details*.
- **Protokoll in der Übersicht** ruhiger gestaltet.
## 1.2.0
- **Neues Layout:** Seitenleiste mit den Bereichen *Betrieb*, *Auswertung* und *System*, dazu eine Kopfleiste mit Status, **Regelung**, **Testmodus** und **Not-Aus** (mit Rückfrage). Das Design bleibt gleich.
- **Neue Übersicht:** Kennzahlen, Energiefluss, Speicher, Überschuss und Protokoll auf einen Blick, plus ein Hinweisband, wenn etwas Aufmerksamkeit braucht.
- **Am Handy:** Leiste unten mit den wichtigsten Seiten und einem „Mehr“-Menü für den Rest.
- **Einstellungen** mit eigener Navigation: *Regelung*, *Sicherheit & Meldungen* und *Darstellung* (Startseite und Dichte, je Gerät gemerkt).
- **Einrichtungsassistent** im neuen Layout; beim ersten Start ist die Seitenleiste ausgeblendet. Die Schritte *Solar* und *Haus* sind zu **Solar und Haus** zusammengefasst.
- **Dashboard-Karte:** Größen *Groß* und *Kompakt*, Tagesverlauf der letzten 24 Stunden, Not-Aus-Knopf mit Rückfrage (benötigt MQTT), Antippen öffnet SOLASI, Akzentfarbe und ein visueller Editor.

## 1.1.0
- **Echte Entitäten über MQTT:** Mit einem MQTT-Broker (z. B. dem Mosquitto-Add-on) legt SOLASI ein Gerät „SOLASI“ mit festen Entitäten an: Leistungen, Ladestand, Zustand, **Energiezähler für das Energie-Dashboard** und die Schalter **Regelung**, **Testmodus** und **Not-Aus**.
  Die Entitäten bleiben nach einem Neustart erhalten und haben einen Verlauf. Ohne Broker läuft alles wie bisher. Neue Seite *System → Entitäten (MQTT)* und ein Eintrag im Selbsttest.
- Dauerhafte Gesamtzähler (kWh) für Solarertrag, Verbrauch, Netzbezug, Einspeisung und Speicher.
- Hinweis: Die Regelgenauigkeit wurde im Simulator mit verschiedenen Reglern verglichen. Die bisherige Regelung liegt bereits nahe am Optimum, deshalb bleibt sie unverändert.
  Eine größere *Schrittweite* (z. B. 30 W) spart rund ein Viertel der Schreibzugriffe auf den Speicher bei nur etwa 3 % mehr Abweichung.

## 1.0.7
- **Not-Aus und Freigabe sind zuverlässiger:** Beim Stoppen sendet SOLASI jetzt immer 0 W und den Rückfall-Modus an den Speicher, auch wenn der zuletzt bekannte Zustand schon zu passen scheint.
  Direkt nach einem Befehl meldet das Gerät seinen neuen Zustand oft verzögert. Dann hätte SOLASI die Leistung stehen lassen können, obwohl der Speicher noch lief. Gilt für alle Speichertypen.

## 1.0.6
- Neue, ausführliche **Anleitung** in Home Assistant (Reiter „Dokumentation“) mit Einrichtung Schritt für Schritt, Sicherheit und Fehlersuche.
- Überarbeitete Kurzbeschreibung im Add-on-Store.

## 1.0.5
- Keine Änderungen an der App.

## 1.0.4
- **Externe Steuerung automatisch einschalten:** Sobald SOLASI live steuert, stellt es den Betriebsmodus des Speichers auf externe Steuerung (bei Anker „third_party_control“),
  auch wenn gerade nichts zu regeln ist. Das geschieht beim Start, beim Einschalten der Live-Steuerung, nach „Fortsetzen“ und wenn der Modus von außen verstellt wird
  (dann höchstens alle 30 Sekunden). Bei Speichern mit Fernsteuerungs-Schalter wird dieser vorher eingeschaltet. Im Testmodus, bei „Regelung aus“, im Not-Aus-Zustand und bei
  Zählerausfall wird nichts geändert. Abschaltbar unter *Regelung → Funktionen*.

## 1.0.3
- **Der Energiefluss zeigt, wohin die Solarleistung geht:** Es gibt jetzt eine eigene Linie *Solar → Speicher*. Beispiel: 780 W Solar, Speicher lädt 260 W, Netz 9 W Bezug →
  520 W Solar → Haus, 260 W Solar → Speicher, 9 W Netz → Haus. Jede Linie trägt ihren Wert. Beim Laden aus dem Netz läuft die Ladeleistung über das Haus in den Speicher.
  Gilt für die Oberfläche und die Dashboard-Karte.

## 1.0.2
- **Behoben:** Beim ersten Einrichten fehlten die Vorschläge ab „Beim Stoppen: Modus setzen auf“. Jetzt stehen sofort alle Sensoren zur Auswahl, und die Sensoren des Geräts
  rücken nach vorn, sobald du die Leistungs-Entität eintippst. Die Rückfall-Optionen erscheinen, sobald der Betriebsmodus gewählt ist.

## 1.0.1
- **Solarstrom direkt ins Haus, auch bei leerem Speicher:** Liegt der Ladestand unter dem Minimum, darf der Speicher so viel abgeben, wie seine Module gerade liefern.
  Die Batterie wird dabei nicht entladen. Abschaltbar unter *Regelung → Funktionen*.
- **Der Eco-Modus begrenzt nur noch den Anteil aus der Batterie.** Die Solarleistung kommt zusätzlich direkt ins Haus.
- **Messart der Leistungssensoren (AC oder Batterie):** Bei Speichern mit Solar an der Batterieseite (z. B. Anker) wird der Hausverbrauch jetzt richtig berechnet.
- **Unbekannt ist nicht 0:** Ist ein Sensor nicht verfügbar, zeigen Übersicht und Karte „–“ statt „0 W“.
- **Sensorliste je Gerät** in den Einstellungen mit aktuellen Werten zum Abgleich mit der Hersteller-App.
- **Selbsttest:** neue Energiebilanz und eine Warnung, wenn Lade-Sensoren nach Batterie- statt Netzleistung aussehen.

## 1.0.0
Erste Version.

- Nulleinspeisung für einen oder zwei Heimspeicher mit gemeinsamem Regler, Eco-Modus, Schwellen, Ladestandsgrenzen, Laden aus Fremd-Überschuss und Abregelung bei vollem Speicher.
- Speichertypen: Anker SOLIX, Zahl mit Vorzeichen, Modus + Leistungen, Ausgangslimit, eigenes Skript. Typen lassen sich mischen.
- Überschusssteuerung für bis zu drei Verbraucher, auch stufenlos für Wallbox und Heizstab.
- Sicherheit: Not-Aus-Knopf, optionaler Not-Aus-Schalter, automatischer Stopp bei Zählerausfall oder Befehlsfehlern, Freigabe der Speicher mit Rückfall-Modus beim Stoppen und Beenden,
  automatisch angelegter Wächter in Home Assistant.
- Selbsttest, Benachrichtigungen, Grundlast lernen, Statistik und Replay.
- Weboberfläche mit Energiefluss, Experten-Schalter und einklappbaren Gruppen, Dashboard-Karte `solasi-card` und Entitäten `sensor.solasi…`.
- Export und Import der Einstellungen.
