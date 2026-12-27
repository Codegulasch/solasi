# SOLASI – Anleitung

🇬🇧 [English version](DOCS.en.md)

> **🧪 Beta:** SOLASI ist noch in der Beta-Phase. Es wurde an einer Anlage mit Anker SOLIX (Solarbank 4) entwickelt und im Alltag erprobt; andere Speichertypen sind nach den Beschreibungen ihrer Integrationen umgesetzt und bisher nur in Simulationen geprüft. Es steuert echte Hardware, Fehler sind möglich. Fang immer im **Testmodus** an, behalte den **Not-Aus** im Blick und prüfe neue Funktionen (zum Beispiel Netz-Laden und Entladesperre) zuerst mit kurzen Versuchen. Die Nutzung erfolgt auf eigene Verantwortung. Rückmeldungen und Fehlerberichte sind willkommen.

SOLASI regelt deinen Batteriespeicher so, dass dein Haus möglichst viel Solarstrom selbst verbraucht: kaum Einspeisung ins Netz, kaum Bezug aus dem Netz.
Alle Einstellungen nimmst du in der Oberfläche von SOLASI vor (Seitenleiste in Home Assistant), du brauchst keine Konfigurationsdatei.

> **Wichtig:** SOLASI steuert echte Hardware. Fang immer im **Testmodus** an (Schritt 5 der Einrichtung) und lerne den **Not-Aus** kennen (Kapitel „Sicherheit“).

## Inhalt

1. [Voraussetzungen](#voraussetzungen)
2. [Einrichtung Schritt für Schritt](#einrichtung-schritt-für-schritt)
3. [Die Oberfläche](#die-oberfläche)
4. [Speichertypen](#speichertypen)
5. [Regelung und Einstellungen](#regelung-und-einstellungen)
6. [Überschuss für Verbraucher, Wallbox und Heizstab](#überschuss-für-verbraucher-wallbox-und-heizstab)
7. [Sicherheit und Not-Aus](#sicherheit-und-not-aus)
8. [Benachrichtigungen](#benachrichtigungen)
9. [Auswertung: Statistik und Replay](#auswertung-statistik-und-replay)
10. [Wärme](#wärme), [Funktionen auswählen](#funktionen-auswählen)
11. [Selbsttest und Energiebilanz](#selbsttest-und-energiebilanz)
12. [Dashboard-Karte](#dashboard-karte)
13. [Feste Entitäten und Energie-Dashboard (MQTT)](#feste-entitäten-und-energie-dashboard-mqtt)
14. [Sicherung der Einstellungen](#sicherung-der-einstellungen)
15. [Häufige Fragen und Fehlersuche](#häufige-fragen-und-fehlersuche)
16. [Datenschutz und Haftung](#datenschutz-und-haftung)

## Voraussetzungen

- Home Assistant mit Add-on-Store (Home Assistant OS oder Supervised).
- Dein Speicher ist in Home Assistant eingebunden. Bei der **Anker SOLIX Solarbank 4 E5000 Pro** über die offizielle Integration *Anker Solix Official*.
- Ein **Sensor für die Netzleistung in Watt** (positiv = Bezug, negativ = Einspeisung), zum Beispiel ein Lesekopf am Stromzähler oder ein Shelly EM.
  Am besten der rohe oder kurz geglättete Wert, nicht ein Durchschnitt über Minuten, sonst reagiert die Regelung träge.
- Empfohlen: Sensoren für die **Solarleistung** und für **Laden und Entladen** deines Speichers.

Nutzt du bisher eine Automation oder einen Blueprint zur Nulleinspeisung, **schalte ihn aus**, bevor SOLASI live steuert. Zwei Regler gleichzeitig arbeiten gegeneinander.

## Einrichtung Schritt für Schritt

1. **SOLASI öffnen.** Die Willkommensseite führt dich zu *Einrichtung*.
2. **Zähler wählen.** Trage den Sensor der Netzleistung ein. Zeigt dein Zähler Einspeisung als positiven Wert, schalte „Vorzeichen umkehren“ ein.
3. **Speicher einrichten.** Wähle den **Speichertyp** und die passenden Entitäten. Die Felder schlagen sie vor, die Sensoren desselben Geräts stehen mit aktuellem Wert vorn.
   Bei der Anker SOLIX sind das:
   - **Leistung (number):** die Entität „Leistungssteuerung“
   - **Leistungsfluss / Richtung (select):** Laden oder Entladen
   - **Betriebsmodus (select):** der Modus des Speichers. SOLASI schaltet ihn auf externe Steuerung (`third_party_control`)
   - **Ladestand (SOC)** sowie, empfohlen, **PV-Leistung**, **Entlade-** und **Ladeleistung**
   - **Beim Stoppen: Modus setzen auf:** der Modus, den der Speicher bekommt, wenn SOLASI stoppt, bei Anker meist „self_consumption“ (in der Anker-App „Eigenverbrauch“)
4. **Messart prüfen.** Messen deine Lade- und Entladesensoren die Batterie oder die Abgabe ans Haus? Bei Anker mit PV-Sensor stimmt „Automatisch“. Details im Kapitel [Selbsttest und Energiebilanz](#selbsttest-und-energiebilanz).
5. **Im Testmodus starten.** Schalte oben **Regelung** ein und lass **Testmodus** an. SOLASI rechnet dann alles durch, sendet aber nichts. Unter *System → Protokoll* steht, was passieren würde
   (zum Beispiel „Test: Speicher A: 0 W → 280 W“).
6. **Selbsttest ausführen** (*System → Selbsttest*). Er meldet fehlende oder falsche Entitäten mit einem Lösungsvorschlag.
7. **Live schalten.** Wenn Richtung und Werte plausibel sind, den **Testmodus ausschalten**. Ab jetzt steuert SOLASI den Speicher und stellt ihn bei Bedarf auf externe Steuerung.

Die Schalter oben wirken sofort und werden automatisch gespeichert. Änderungen in den Formularen gelten erst nach **Speichern**.

## Die Oberfläche

Links steht die Seitenleiste, am Handy eine Leiste unten (der Rest steckt im Menü **Mehr**).

| Bereich | Inhalt |
|---|---|
| **Steuern** | Die Schaltzentrale: Betrieb *Aus / Test / Live*, Modi, Energiefluss, je Speicher Schnellaktionen (*Entladen sperren*, *Aus Netz laden*, *Pause*) und aufklappbare *Grenzen*, Netz-Laden und „Laufende Eingriffe“. Unterseite *Netz-Laden & Sperre* mit allen Optionen |
| **Fluss** | Kennzahlen, Zähler, Energiefluss, Verlauf, Speicher, Überschuss, Protokoll (die frühere Übersicht, blockweise anordenbar) |
| **Verlauf** | *Statistik* (inkl. Tagesverlauf und Wasser) und *Was-wäre-wenn* |
| **Geräte** | *Stromfresser* |
| **Automatik** | Zeitpläne und Wenn-dann-Regeln |
| **Einrichtung** | *Übersicht*, *Speicher*, *Zähler*, *Phasen*, *Überschuss*, *Ziele*, *Regelung*, *Sicherheit & Meldungen*, *Darstellung*, *Assistent*, *Konten* |
| **System** | *Gesundheit* (Selbsttest), *Protokoll*, *Dashboard-Karte*, *Entitäten (MQTT)*, *Update* (Experten-Modus) |

**Suchen und Befehle (Strg+K bzw. Cmd+K):** Öffnet eine Suche für Aktionen und Einstellungen. „sperren 4“ sperrt das Entladen eines Speichers für 4 Stunden, „live“ schaltet den Betrieb um, „sicherung“ springt zur Hauptsicherung. Mit ↑ ↓ wählen, Enter führt aus, Esc schließt. Das Suchsymbol in der Kopfleiste öffnet sie ebenfalls (auch am Handy).

**Speicher einrichten:** Oben stehen die *Wichtigen Einstellungen* (Name, Mindest- und Höchst-Ladestand, Leistungen, Kapazität). Darunter liegen *Verbindung & Entitäten*, *Messwerte*, *Grenzen im Speicher* und *Umladen & Abregelung* als aufklappbare Abschnitte mit Status („alles erkannt“, „n Entitäten unbekannt“). Ein Abschnitt öffnet sich von selbst, wenn etwas fehlt. Die klassische Ansicht (*Darstellung*) bringt die alten Menüs zurück.

Die Kopfleiste zeigt Verbindung und Modus (**Live**, **Testmodus**, **Beobachten** oder **Gestoppt**) und enthält die Schalter **Regelung** und **Testmodus** sowie den **Not-Aus**, der vor dem Auslösen nachfragt.
Ein Hinweisband erscheint, wenn etwas Aufmerksamkeit braucht. Unter *Einstellungen → Darstellung* wählst du Startseite und Dichte; beides gilt nur für das jeweilige Gerät.

**Der Verlauf** unter dem Energiefluss zeigt die letzten 24 Stunden: Solar als Fläche, Haus als Linie, der Punkt ist der aktuelle Wert. Die Dashboard-Karte zeigt dieselbe Grafik.

**Den Energiefluss lesen:** Die Ladeleistung der Batterie kommt zuerst aus der Solarleistung (Linie *Solar → Speicher*), der Rest geht ins Haus. Reicht die Solarleistung nicht, kommt der Rest der Ladung aus dem Netz
und läuft über das Haus in den Speicher. Beim Entladen gibt der Speicher über die Linie *Speicher → Haus* ab. Die Verteilung ist aus den Messwerten abgeleitet, die Anlage meldet sie nicht selbst.
Unbekannte Werte zeigt SOLASI als „–“, nie als 0 W.

## Speichertypen

SOLASI ist nicht auf einen Hersteller festgelegt. Je Speicher wählst du unter *Einrichtung* den **Speichertyp**. Typen lassen sich mischen.

| Typ | So wird gesteuert | Passt z. B. zu |
|---|---|---|
| Anker SOLIX (Betrag + Richtung) | Zahl für die Leistung, Auswahl für die Richtung | Anker Solarbank 4 E5000 Pro |
| Eine Zahl mit Vorzeichen | Eine Zahl: positiv = Entladen, negativ = Laden (umstellbar), optional Arbeitsmodus | Marstek im Passiv-Modus |
| Modus + Leistungen | Auswahl Stop / Laden / Entladen plus Zahlen für Entlade- und Ladeleistung, optional Fernsteuerung und Arbeitsmodus | Marstek über Modbus |
| Ausgangslimit (nur Entladen) | Eine Zahl begrenzt die Abgabe, kein Laden aus dem Netz | Wechselrichter-Limit (z. B. über OpenDTU) |
| Eigenes Skript | Ruft ein Home-Assistant-Skript auf | alles andere (Victron, Huawei, Sungrow …) |

Speichertypen ohne Netzladen (Ausgangslimit, Modus ohne Ladezahl) werden bei Überschuss nie zum Laden eingeplant.

**Kapazität und Gesamt-Ladestand:** Trage je Speicher die nutzbare Kapazität in kWh ein (*Einrichtung*, zum Beispiel 5 oder 10). Der Gesamt-Ladestand im Energiefluss ist danach nach Kapazität gewichtet und steht auch in kWh da. Mit Standardwert 5 kWh bei jedem Speicher wäre er sonst ein einfacher Durchschnitt.

**Nur beobachten:** Regelt die Hersteller-App einen Speicher selbst (zum Beispiel Anker Solix mit Smart Meter und Nullexport), schalte bei diesem Speicher „Nur beobachten“ ein. SOLASI liest dann Ladestand und die echten Leistungssensoren, schreibt aber nichts auf den Speicher, setzt keinen Modus und gibt ihn beim Stoppen nicht zurück. Leistung und Richtung müssen nicht eingetragen sein. Den Rest regelt SOLASI mit den anderen Speichern. Sein Beitrag steht trotzdem in Energiefluss, Verlauf und Gesamt-Ladestand.

**Entladegrenze und Ladeobergrenze:** Viele Speicher haben eigene Grenzen (bei Anker in der App einstellbar). Darunter gibt der Speicher nichts ab, darüber lädt er nicht, egal was SOLASI anfordert. Trage bei jedem Speicher die Entitäten „Entladegrenze“ und „Ladeobergrenze“ ein (*Einrichtung*, beide optional). SOLASI nimmt dann als Mindest-Ladestand den höheren Wert aus Entladegrenze und dem eigenen Mindest-Ladestand und sieht den Speicher ab der Ladeobergrenze als voll an. Mit dem Schalter **„Grenzen in den Speicher schreiben“** (je Speicher) schreibt SOLASI seine eigenen Werte dort hinein: den Mindest-Ladestand in die Entladegrenze, den Höchst-Ladestand in die Ladeobergrenze. Jeder Speicher kann einen **eigenen Mindest- und Höchst-Ladestand** haben, leer gilt der globale Wert aus „Akku-Grenzen & Eco“. SOLASI prüft alle paar Minuten und setzt abweichende Werte zurück, auch wenn sie in der Hersteller-App geändert wurden. Ohne den Schalter liest SOLASI die Werte nur. Hysterese und Eco bleiben in SOLASI. Der Selbsttest zeigt Soll und Ist je Speicher.

**Notstromreserve:** Trägst du bei einem Speicher die Entität „Notstromreserve“ ein (optional, nur lesen), behandelt SOLASI sie wie die Entladegrenze: Darunter gibt der Speicher nichts ab, der Mindest-Ladestand ist der höchste Wert aus eigenem Minimum, Entladegrenze und Notstromreserve.

**Überschuss in anderen Speicher umladen:** Ist ein Speicher voll und ein anderer kann per AC laden („Laden aus dem Netz“ an, Leistungsfluss-Option für Laden vorhanden), regelt SOLASI den vollen nicht ab. Die Solarleistung des vollen Speichers wird eingespeist, der andere lädt sie wieder ein, sobald der Überschuss über der Einschaltschwelle liegt. Dabei entstehen Wandlungsverluste von etwa 10–15 %, außerdem steigt der gemessene Hausverbrauch um die Ladeleistung. SOLASI zeigt diesen Anteil als „durchgereicht“ (Hauskachel ohne Ladeleistung) und rechnet ihn aus Tagesverbrauch, Autarkie und Grundlast-Lernen heraus; abschaltbar unter *Darstellung → Energiefluss*. Mit dem Schalter *Überschuss in anderen Speicher umladen* (Funktionen) lässt sich das abschalten, dann wird wie bisher abgeregelt. Sind alle Speicher voll, wird immer abgeregelt.

**Energiefluss einstellen:** Unter *Einstellungen → Darstellung → Energiefluss* wählst du die Vorlage (Gesamt-Solar oben, Paare, Kompakt), blendest Kacheln ein oder aus, legst den Platz des Netzes fest und sortierst die Anlagen. Die Dashboard-Karte übernimmt die Einstellung. Je Karte geht es mit `flow_layout` (auto, total, pairs, compact), `flow_hide` (Liste aus total, solar, bat, grid, house), `flow_grid_pos` (auto, mid, side) und `flow_order` (Liste der Anlagennamen).

**Speicher, der nichts liefert:** Fordert SOLASI von einem Speicher mehr als 30 W an und kommt etwa 90 Sekunden lang nichts an (unter 10 W), gilt er als „gesperrt“, zum Beispiel wegen einer Grenze im Gerät. Die Anzeige zeigt „Grenze“, die Überschrift nennt es, und der andere Speicher übernimmt. Steigt der Ladestand um 3 Prozentpunkte oder sind 20 Minuten vergangen, fragt SOLASI ihn wieder an. Das gilt nur bei eingeschalteter Regelung ohne Testmodus und nicht für Speicher im Modus „Nur beobachten“. Die Überschrift zeigt immer, was wirklich fließt, nicht den Sollwert.

**Speicher in der Übersicht und Statistik:** Die Kachel „Aus Speichern heute“ (mit der geladenen Menge darunter) erscheint, wenn *Zähler → Solarertrag, Netzbezug und Speicher heute dazu* eingeschaltet ist. Das Diagramm in der Statistik zeigt zusätzlich, wie viel je Tag aus den Speichern kam. Die Werte beginnen mit dem ersten Tag, an dem SOLASI diese Version nutzt.

**Menü am Handy:** Auf kleinen Bildschirmen steht die Schnellleiste mit Übersicht, Speicher, Statistik, Überschuss und „Mehr“ oben, damit sie nicht hinter der Browserleiste verschwindet.

**Farbverlauf der Karte:** Die Dashboard-Karte hat wie die Übersicht im Add-on einen sanften Verlauf im Hintergrund. Mit der Karten-Option `gradient: false` (im Editor „Farbverlauf im Hintergrund“) bleibt sie einfarbig, `accent` ändert die Farbe.

> **Stand:** Die Anker SOLIX ist im Praxiseinsatz entwickelt und getestet. Die anderen Typen sind nach den Beschreibungen der jeweiligen Integrationen umgesetzt und bisher nur in Simulationen geprüft.
> Beobachte sie bitte zuerst im Testmodus und gib gern Rückmeldung.

**Eigenes Skript:** SOLASI ruft das Skript mit diesen Feldern auf. Beim Zurückgeben des Speichers (Not-Aus) ist `mode` gleich `release` und `power_w` gleich 0.

```yaml
script:
  mein_speicher_setzen:
    fields:
      power_w: { description: "Sollwert in W: positiv = Entladen, negativ = Laden" }
      mode:    { description: "discharge, charge, idle oder release" }
      unit:    { description: "Name des Speichers" }
    sequence:
      - action: number.set_value
        target: { entity_id: number.mein_speicher_leistung }
        data: { value: "{{ power_w }}" }
```

SOLASI merkt sich beim Skript den zuletzt gesendeten Sollwert, weil er sich nicht auslesen lässt.

## Regelung und Einstellungen

### Wie SOLASI regelt
SOLASI liest den Zähler und rechnet daraus den Sollwert für den Speicher. Es lässt bewusst ein paar Watt Netzbezug übrig (voreingestellt 10 W), damit kein Akkustrom ins Netz fließt.
Bei zwei Speichern wird der Sollwert aufgeteilt: gleichmäßig, nach Ladestand oder nacheinander.

### Funktionen (*Einstellungen → Regelung*)
Jede Funktion lässt sich einzeln ein- und ausschalten.

| Funktion | Was sie tut |
|---|---|
| **Eco-Modus** | Begrenzt die Abgabe aus der Batterie bei niedrigem Ladestand auf die Grundlast, damit der Akku bis zum Morgen reicht. Solarleistung kommt zusätzlich direkt ins Haus |
| **Schwellen verwenden** | Reagiert erst ab einer Mindestabweichung (voreingestellt 120 W ein, 80 W aus). Verhindert unruhiges Schalten |
| **Laden aus Fremd-Überschuss erlauben** | Der Akku darf auch mit Überschuss anderer Erzeuger am Zähler geladen werden |
| **Strenge Nulleinspeisung bei vollem Speicher** | Ein voller Speicher wird auf „Entladen“ gestellt, damit die Solarleistung gedrosselt wird statt ins Netz zu gehen. Ob der Speicher das umsetzt, hängt von seiner Firmware ab. Der Selbsttest beobachtet es |
| **Externe Steuerung automatisch einschalten** | Sobald SOLASI live steuert, stellt es den Betriebsmodus des Speichers auf externe Steuerung (bei Anker `third_party_control`): beim Start, nach „Fortsetzen“ und wenn der Modus von außen verstellt wird. Zum Zurückgeben dient der Not-Aus |
| **PV direkt ins Haus geben, auch bei leerem Speicher** | Liegt der Ladestand unter dem Minimum, darf der Speicher trotzdem so viel abgeben, wie seine Module gerade liefern. Die Batterie wird dabei nicht entladen. Braucht den PV-Sensor |
| **Solar zuerst** | Hat ein Speicher gerade genug Sonne für den Hausbedarf, deckt er ihn mit den Modulen und gibt nichts aus der Batterie ab – der Akku lädt dabei weiter. Erst der Rest wird nach der gewählten Aufteilung (z. B. „nach Ladestand“) aus den Batterien geholt. Braucht den PV-Sensor je Speicher. Voreingestellt an |
| **Failsafe** | Fällt der Zähler aus, gehen die Speicher auf 0 W. Fließt noch Leistung, obwohl 0 W gewollt sind, wird 0 W erneut gesendet |

### Grenzen und Akku
- **Gesamtlimit Entladung / Laden:** Voreingestellt sind vorsichtige 800 W für die Abgabe. Passe es an deine Anlage und die Vorgaben deines Netzbetreibers an.
- **Nicht entladen unter / Nicht laden über:** Ladestandsgrenzen (voreingestellt 15 % und 99 %). Eine Hysterese verhindert Hin- und Herschalten an der Grenze.
- **Eco-Modus ab mittlerem Ladestand** (voreingestellt 35 %) und **Eco-Entladeleistung** (150 W) legen fest, wann und wie stark Eco bremst.
- **Leere Speicher:** An der Entladegrenze gilt ein Speicher als „leer, nur Solar“ und gibt nur seine aktuelle Solarleistung ins Haus (Höchstwert der letzten 60 Sekunden bzw. nachgewiesene Abgabe). Erst **„Wiedereinstieg“** Punkte über der Grenze (voreingestellt 5) entlädt er wieder aus der Batterie. Die Übersicht zeigt dann „Nur Solar“.
- **Grundlast lernen:** Mit „Eco-Leistung aus gelernter Grundlast“ misst SOLASI nachts den Verbrauch deines Hauses und passt die Eco-Leistung selbst an (Median der letzten sieben Nächte plus Zuschlag).
  Dafür braucht es Sensoren für Laden und Entladen oder einen Hausverbrauchs-Sensor. Der gelernte Wert steht in den Einstellungen und als `sensor.solasi_base_load`.

### Sensoren und Messart
Unter *Einrichtung* zeigt jeder Speicher die **Sensoren desselben Geräts mit aktuellem Wert**. Vergleiche sie mit der Hersteller-App, um Solar, Laden und Entladen zu finden.

**Messart der Leistungssensoren:**

| Messart | Bedeutung | Abgabe ins Haus |
|---|---|---|
| Batterie (DC) | Lade- und Entladeleistung der Batterie (typisch bei Anker) | Solar + Batterie |
| Haus-Anschluss (AC) | Leistung, die der Speicher ans Haus abgibt bzw. aus dem Netz zieht | direkt gemessen |

„Automatisch“ nimmt bei Anker mit PV-Sensor die Batterieseite, sonst AC. Beispiel Anker: 540 W Solar, Batterie lädt 140 W → 400 W gehen ins Haus.

## Überschuss für Verbraucher, Wallbox und Heizstab

Unter *Betrieb → Überschuss* richtest du bis zu **drei Verbraucher** ein, die laufen, wenn mehr Solarstrom da ist, als das Haus braucht. Dort schaltest du die Funktion auch ein.
Der **Überschuss-Test** protokolliert nur, was geschaltet würde.

- **Quelle des Überschusses:** *PV minus Hausverbrauch* (empfohlen, braucht PV-Sensoren), *Einspeisung ins Netz* oder ein *eigener Sensor*.
- **Ein- und Ausschalten:** Jeder Verbraucher hat eine Einschaltschwelle (Überschuss in Watt), eine Ausschaltschwelle (Defizit), Verzögerungen, Mindestlaufzeit und Mindestpause. Die Verbraucher haben eine Reihenfolge,
  der erste hat Priorität. Niedrigere Prioritäten bekommen sinnvollerweise kleinere Ausschaltschwellen, damit sie zuerst ausgehen.
- **Ladestand-Bedingung:** Verbraucher laufen erst, wenn der mittlere Ladestand einen Wert erreicht hat. So haben die Speicher Vorrang.
- **Stufenlos (Wallbox, Heizstab):** Trage eine Entität (number) für den Ladestrom bzw. die Leistung ein, dazu die **Watt pro Einheit** (Wallbox einphasig 230 W je Ampere, dreiphasig 690 W je Ampere, Heizstab in Watt: 1),
  Mindest- und Maximalleistung. SOLASI führt den Wert dem Überschuss nach und rundet auf die Schrittweite der Entität ab, damit sie den Überschuss nie übersteigt.
- **Nicht aus dem Akku versorgen:** Der Speicher speist diesen Verbraucher dann nicht, er läuft aus Solarstrom oder Netz.

## Sicherheit und Not-Aus

Ein Speicher im externen Modus arbeitet mit dem **letzten Sollwert** weiter, auch wenn niemand mehr regelt. SOLASI sichert das in mehreren Schichten ab:

1. **Not-Aus-Knopf (⛔) oben.** Er stoppt SOLASI sofort. Alle Speicher gehen auf 0 W und in den **Rückfall-Modus** (zum Beispiel Eigenverbrauch). SOLASI prüft danach, ob der Modus gesetzt wurde, und meldet es, wenn nicht.
   Der Knopf wird zu **▶ Fortsetzen**. Der Stopp bleibt auch nach einem Neustart bestehen.
2. **Not-Aus-Schalter in Home Assistant** (optional, *Sicherheit & Meldungen*): Ist ein gewählter Schalter „an“, stoppt SOLASI, wird er „aus“, läuft es weiter. So lässt sich SOLASI auch aus Automationen oder per Taster stoppen.
3. **Automatisch stoppen** bei Zählerausfall (voreingestellt nach 5 Minuten, bis dahin stehen die Speicher auf 0 W) und wenn Steuerbefehle wiederholt fehlschlagen. Auf Wunsch macht SOLASI danach nach 5 ruhigen Minuten selbst weiter,
   sonst bleibt es gestoppt, bis du „Fortsetzen“ drückst.
4. **Freigabe beim Beenden:** Stoppst, startest oder aktualisierst du das Add-on, gibt SOLASI die Speicher frei. Ebenso, wenn du die Live-Steuerung ausschaltest oder in den Testmodus wechselst.
5. **Wächter für den Absturz.** Fällt SOLASI plötzlich komplett aus, kann es selbst nichts mehr zurückstellen. Deshalb sendet es alle 30 Sekunden ein Lebenszeichen und legt in Home Assistant die Automation **„SOLASI Wächter“** an.
   Sie läuft unabhängig: Bleibt das Lebenszeichen länger aus (voreingestellt 3 Minuten) oder meldet sich SOLASI nach einem Neustart von Home Assistant nicht, stellt sie die Speicher auf den Rückfall-Modus und schickt eine Meldung.
   Beendest du SOLASI selbst, greift der Wächter nicht ein, weil die Speicher dann schon frei sind. SOLASI hält die Automation aktuell. Änderungen, die du von Hand an ihr vornimmst, werden überschrieben.
   Darf SOLASI keine Automation anlegen, zeigt *Sicherheit & Meldungen* den fertigen Text zum Einfügen.

**Rückfall-Modus festlegen:** Trage ihn bei jedem Speicher unter *Einrichtung* im Feld „Beim Stoppen: Modus setzen auf“ ein. Ohne ihn bleibt der Speicher im externen Modus mit 0 W.

**Möchtest du kurz in der Hersteller-App umstellen?** Nimm vorher den Not-Aus, sonst stellt SOLASI den Modus nach spätestens 30 Sekunden zurück.

**Grenzen:** Ist Home Assistant selbst nicht erreichbar, kann SOLASI keine Befehle senden. Beachte die gesetzlichen Einspeisegrenzen deiner Anlage.

## Benachrichtigungen

Unter *Einstellungen → Sicherheit & Meldungen* wählst du ein Ziel, zum Beispiel `notify.mobile_app_dein_handy` für eine Mitteilung aufs Handy oder `persistent_notification` für die Glocke in Home Assistant.
Gemeldet wird bei: Zähler ohne Meldung, Speicher nicht erreichbar, Speicher leer, Einspeisung trotz vollem Speicher, fehlschlagende Steuerbefehle und wenn SOLASI gestoppt wurde.
Eine Meldung kommt erst, wenn die Störung eine einstellbare Zeit dauert, dieselbe Meldung wiederholt sich frühestens nach einer Sperrzeit, und bei Entwarnung folgt eine Nachricht. Mit **Testnachricht senden** prüfst du das Ziel.

## Auswertung: Statistik und Replay

**Statistik:** Pro Tag siehst du Verbrauch, Solarertrag, Netzbezug, Einspeisung und Speicherdurchsatz, dazu **Autarkie**, **Eigenverbrauch** und Beträge nach deinen Preisen (*Sicherheit & Meldungen → Preise*).
Die Werte sind Näherungen. Für den Hausverbrauch braucht SOLASI Sensoren für Laden und Entladen (oder einen Hausverbrauchs-Sensor).

**Replay:** *Auswertung → Replay* spielt echte Verlaufsdaten der letzten Stunden (bis 72) durch die Regelung. Du kannst einzelne Einstellungen ändern und siehst Netzbezug, Einspeisung, Ladestand, Eco-Zeit und
Schaltvorgänge im Vergleich zu den gemessenen Werten und zu deinen aktuellen Einstellungen. Voraussetzung sind Netzsensor sowie je Speicher Ladestand, Lade- und Entladeleistung und PV-Leistung, außerdem ein aktiver Recorder.
Das Replay ist eine **Näherung**. Der „Modell-Check“ zeigt, wie weit die Simulation mit deinen Einstellungen vom Gemessenen abweicht. Mit der Annahme „Firmware drosselt PV bei vollem Speicher“ spielst du beide Möglichkeiten durch.

## Wärme

Unter **Wärme** steuerst du Heizkörper-Thermostate, z. B. die tado-Räume aus Home Assistant. Zuerst unter *Einrichtung → Funktionen* **Wärme** einschalten, dann unter *Wärme → Einrichten* die Räume anlegen: Die Thermostate (`climate`-Entitäten) werden als Vorschläge angeboten. Die Sensoren des Geräts (Temperatur, Ziel, Heizung %, Fenster, Verbindung, z. B. bei tado CE) findet SOLASI selbst; im Einrichten lassen sie sich je Raum überschreiben. Dazu Komfort- und Abwesend-Temperatur je Raum.

- **Räume:** Ist- und Solltemperatur, „heizt“, Ventilstellung, Fensterhinweis. Mit **−/+** änderst du den Soll in 0,5-Schritten (gesendet wird kurz nach dem letzten Tipp). **Auto** gibt den Raum an den Zeitplan des Herstellers zurück, **Boost** heizt für die eingestellte Zeit auf die Boost-Temperatur und springt dann zurück auf Auto, **Aus** schaltet das Thermostat ab.
- **Haus** (oben auf *Räume*): *Automatik, Komfort, Nacht, Abwesend, Urlaub* für alle Räume, optional mit **Dauer** – danach wieder Automatik. Nacht ist Komfort minus die eingestellte Absenkung. Der **Haus-Regler ±°C** verschiebt alle Räume gemeinsam; stellst du ihn zurück, sind die Sollwerte wieder wie vorher (Räume aus oder im Boost bleiben unberührt). Mit Automatik und Haus-Regler gilt: tado behandelt eine Temperaturänderung als manuelle Überschreibung bis zum nächsten Zeitplanwechsel.
- **Wärmepumpe:** Unter *Einrichten* die Sensoren zuordnen; SOLASI zeigt Leistung, COP (Wärme ÷ Strom) und Temperaturen. Steuern lässt sie sich noch nicht.
- Die Zeitpläne bleiben beim Hersteller (tado); SOLASI ändert sie nicht.

### Wärmeerzeuger, Heizöl und Statistik

Unter *Wärme → Einrichten → Wärmeerzeuger* legst du an, womit du heizt: **Öl, Gas, Pellets, Wärmepumpe, Fernwärme oder Strom** – auch mehrere. Der Erzeuger wird nur **beobachtet**, SOLASI schaltet ihn nie. Den Verbrauch holt SOLASI aus der besten Quelle, die du angibst:

1. **Zähler** (hat Vorrang): eine steigende Entität in m³, kWh oder Liter, z. B. ein Gaszähler.
2. **Leistung** bei kWh-Erzeugern (Wärmepumpe, Strom): die Leistung wird über die Zeit zu kWh aufsummiert.
3. **Laufzeit × Durchsatz** (Öl, Gas, Pellets): *Läuft er gerade?* aus einer **Leistung** (läuft ab einer Schwelle in W, z. B. ein Shelly an Brenner oder Steckdose), einem **Status** (an/aus) oder einem **Betriebsstundenzähler**. Der Durchsatz je Stunde steht auf dem Typenschild des Brenners (Öl grob Feuerungsleistung ÷ 10 in l/h) und wird bei jeder Volltank-Lieferung automatisch nachgezogen.
4. **Nur Lieferungen und Wetter:** Trägst du Lieferungen mit „Tank danach voll“ ein, kennt SOLASI den Verbrauch zwischen zwei Füllungen und verteilt ihn nach Heizgradtagen (Raum 20 °C, Heizgrenze 15 °C) auf die Tage. Dafür unter *Außentemperatur* eine Wetter-Entität oder einen Sensor wählen.

**Schwelle für „läuft“:** An einer Steckdose hängen oft Regelung, Pumpe und Ölvorwärmer mit. Die Schwelle muss daher zwischen Bereitschaft und Brennerbetrieb liegen. Auf der Seite *Heizkessel* zeigt **Kurve laden** die Leistung der letzten 6 Stunden samt Schwelle. Der Shelly sollte nur messen: „nach Stromausfall: an“ und kein Schalten aus der Ferne.

**Heizöl (Tankseite):** *Tankstand ablesen* (ein Feld je Tank, die Summe zählt) und *Lieferung eintragen*. Daraus rechnet SOLASI den Stand weiter, schätzt die **Reichweite** (Stand ÷ Ø der letzten 14 Tage) und zeigt Verbrauch, kWh und Kosten für Monat und Jahr. Der Preis kommt aus der letzten Lieferung. Ein Grenzwertgeber (Überfüllsicherung) liefert keinen Füllstand und wird nicht genutzt.

**Wärme-Statistik** (unter *Verlauf → Statistik → Reiter „Wärme“*): Energie (kWh) und Kosten je Erzeuger, bei 14 bis 90 Tagen je Tag, bei einem Jahr je Monat, mit Vergleich zum Vorjahr, sobald Daten vorliegen. **Effizienz** ist der Verbrauch je Heizgradtag – sinkt der Wert, hat sich Dämmung oder Anlage verbessert. Die **Heizkennlinie** trägt jeden Tag als Punkt auf (Außentemperatur gegen kWh); daraus rechnet SOLASI eine Gerade und sagt, was das Haus bei 0 °C oder −5 °C braucht. Sie erscheint ab sieben Heiztagen mit Außentemperatur und Verbrauch. Die **Heatmap** zeigt aus der Laufzeit, zu welchen Stunden der Erzeuger läuft (die ersten 14 Tage füllen sich ab dem Update). Dazu Rangliste der Räume nach Heizzeit, Strom + Wärme je Monat (Netzbezug × Bezugspreis) und je Raum Ø Ist, Ø Soll, Heizzeit und Verlauf. Aufgezeichnet wird, solange das Modul Wärme an ist; Räume und Außentemperatur im Takt von 30 Sekunden, gespeichert wird alle paar Minuten.

**Brennstoffpreise:** Unter *Einrichten → Brennstoffpreise* führst du je Brennstoff eine Liste „Preis ab Datum“. Pellets rechnest du in € je kg (0,33 € je kg = 330 € je t). SOLASI nimmt für jeden Tag den **jüngsten** Preis bis dahin – aus einer eingetragenen Lieferung, der Liste oder der Live-Quelle. Als Live-Quelle (z. B. ein Preisportal) trägst du eine Entität aus Home Assistant ein, etwa einen REST-Sensor, und einen Faktor zur Einheit (liefert das Portal € je 100 l, ist er 0,01). Den Wert merkt sich SOLASI einmal je Tag; fällt die Quelle aus, gilt der letzte Preis weiter.

**Durchsatz:** Beim Erzeuger kannst du die **Feuerungsleistung** (Typenschild, kW) eintragen; *Durchsatz aus Leistung berechnen* teilt sie durch die Energie je Einheit (Öl 22 kW ÷ 9,96 ≈ 2,2 l/h). Danach kalibriert sich der Wert selbst: aus den zwei jüngsten bekannten Tankständen (Volltank-Lieferung, Lieferung mit Stand danach oder Ablesung) und der Laufzeit dazwischen. Dafür sind mindestens 8 Stunden Laufzeit und 80 % erfasste Tage nötig.

**Pelletofen mit Leistungsstufen:** Beim Erzeuger „Pellets“ mit Status oder Leistung als Quelle erscheint der Block *Leistungsstufen*. Trage die Entität der aktuellen Stufe ein (Zahl, auch „P3“), den Verbrauch bei Stufe 1 und bei der höchsten Stufe (MCZ: etwa 0,85 und 2,7 kg/h) und die Anzahl der Stufen. Dazwischen steigt der Verbrauch linear an; ein Korrekturfaktor gleicht Abweichungen zu deinen Ablesungen aus. Ohne Entität zählt der feste Durchsatz.

**Raumkarte und Raum-Blatt:** Die Kacheln sind nach der Ist-Temperatur eingefärbt. Trage unter *Einrichten* je Raum eine **Etage** ein (z. B. EG, OG), erscheint ein Etagen-Umschalter. Ein Tipp auf die Kachel öffnet das Raum-Blatt mit Soll, Auto/Boost/Aus und dem 24-Stunden-Verlauf. Die **Aufheizzeit** misst SOLASI bei jedem Heizlauf (mindestens 10 Minuten und 0,3 °C Anstieg); nach drei Läufen steht sie da. Der 24-Stunden-Verlauf wird im 15-Minuten-Raster gespeichert und füllt sich nach dem Update.

**Übersicht:** Mit eingerichtetem Erzeuger zeigt die Übersicht zusätzlich die Kacheln *Heizung* (Leistung, läuft/aus, kWh heute) und – bei Öl/Pellets – *Heizöl* (Liter heute, Tankstand, Reichweite).

## Funktionen auswählen

Unter *Einrichtung → Funktionen* schaltest du Bereiche einzeln ein oder aus: Steuern, Netz-Laden, Stromfresser, Phasen, Überschuss, Automatik, Was-wäre-wenn, Wärme. Ausgeblendete Bereiche verschwinden aus Menü, Schnellwahl und Suche. Einstellungen und Daten bleiben erhalten. Stromfresser (Aufzeichnung) und Wärme pausieren dann im Hintergrund; eine laufende Überschuss-Steuerung oder Automatik schaltest du dort selbst aus.

## Selbsttest und Energiebilanz

**System → Selbsttest** zeigt:

- **Systemprüfung:** Sie prüft alle gewählten Entitäten (gibt es sie, liefern sie Zahlen, stimmt die Einheit, gibt es die nötigen Optionen) und nennt zu jedem Problem eine Lösung. Außerdem prüft sie Rückfall-Modus, Not-Aus-Schalter und Benachrichtigungen.
- **Energiebilanz:** Solar, Batterie, Abgabe ins Haus, Netz und Haus, berechnet aus deinen Sensoren. **Vergleiche diese Werte mit der Hersteller-App.** Weichen sie ab, ist meist die Sensorauswahl oder die Messart falsch.
  Eine Warnung erscheint auch, wenn Ladesensoren eher nach Batterie- als nach Netzleistung aussehen.
- **Abregelung bei vollem Speicher:** SOLASI beobachtet bei vollen Speichern und Sonne, ob trotzdem eingespeist wird. Nach drei Minuten Einspeisung gilt die Abregelung als *nicht wirksam*, dann dürfen Verbraucher früher laufen
  und du bekommst eine Meldung. Bleibt der Zähler ausgeglichen, gilt sie als *bestätigt*.

## Zähler und Tagesverbrauch

Unter *Betrieb → Zähler* zeigst du weitere Zähler aus Home Assistant in SOLASI und in der Dashboard-Karte, zum Beispiel **Zählerstand Strom** (kWh) oder **Wasserzähler** (m³). Die Reihe steht ganz oben, getrennt vom Energiefluss.

- **Tagesverbrauch:** die große Kachel zeigt, was das Haus heute verbraucht hat. Sie lässt sich abschalten.
- **Zähler hinzufügen:** wähle den Sensor, gib Name, Symbol und Farbe an. Es sind bis zu acht Zähler möglich. Geeignet sind Sensoren, die nur hochzählen. Einheit und Nachkommastellen übernimmt SOLASI vom Sensor.
- **Verbrauch heute:** bei jedem Zähler lässt sich die Differenz zum Tagesbeginn anzeigen, zum Beispiel „+0,18 kWh heute“. **Wasserzähler** (Einheit m³, Symbol Wassertropfen oder „Wasser“ im Namen) zeigen den Verbrauch heute in **Litern** („+180 l heute“); der Zählerstand bleibt in m³. SOLASI merkt sich dafür den ersten Wert des Tages. Beim ersten Start mitten am Tag zählt der Verbrauch ab diesem Zeitpunkt. Wird ein Zähler getauscht oder zurückgesetzt, beginnt die Zählung neu.
- **Solarertrag und Netzbezug heute** lassen sich als weitere Kacheln dazuschalten.
- **Reihenfolge:** auf derselben Seite ordnest du alle Kacheln mit Pfeilen an. Die Karte übernimmt sie; mit `meters_order` (z. B. `[day, "m:sensor.wasser", pv, imp]`) bekommt eine Karte eine eigene Reihenfolge, im Editor mit Pfeilen. Steht der Tagesverbrauch an erster Stelle, wird er groß dargestellt, sonst sind alle Kacheln gleich groß.

## Statistik einer Kachel

Tippe in der Übersicht auf eine Kachel (Tagesverbrauch, Zähler, Solarertrag, Netzbezug), um deren Verlauf zu sehen: Balken je Tag für 7, 30 oder 90 Tage, dazu Summe, Durchschnitt und höchster Tag. Bei Zählern liest SOLASI die Tageswerte aus der Langzeitstatistik von Home Assistant; hat der Sensor keine (er braucht `state_class: total_increasing`), wird der Recorder-Verlauf ausgewertet. Wasserzähler zeigen Liter. In der Dashboard-Karte öffnet das Antippen einer Zählerkachel stattdessen Verlauf und Statistik des Zählers in Home Assistant.

## Blöcke anordnen

Unter *Einstellungen → Darstellung → Anordnung* legst du die Reihenfolge der Blöcke in **Übersicht** (Kennzahlen, Zähler, Energiefluss, Verlauf, Speicher, Überschuss, Protokoll) und **Tagesverlauf:** Im Reiter *Tagesverlauf* der Statistik siehst du jeden Tag in 5-Minuten-Schritten: Solar (gelb), Haus (grau), aus Speichern (türkis), Netzbezug (rot) und Speicher lädt (blau). Blättere mit ◀ ▶ oder wähle ein Datum; Maus oder Fingertipp zeigt Uhrzeit, Leistungen und Ladestand. Aufgezeichnet wird ab Version 2.5.0 (400 Tage), frühere Tage fehlen.

**Lücken im Tagesverlauf:** Fehlen 5-Minuten-Felder (z. B. nach einem Neustart), füllt SOLASI sie aus dem Verlauf von Home Assistant nach, nach dem Start und danach stündlich. Das setzt voraus, dass die Sensoren für Netz, Speicher und Solar im HA-Recorder aufgezeichnet werden. Nachgefüllte Werte sind etwas gröber, eigene Aufzeichnungen haben Vorrang. Was auch HA nicht hat, wird schraffiert.

**Stromfresser-Tagesverlauf:** Im Reiter *Tagesverlauf* der Stromfresser siehst du alle Geräte eines Tages gestapelt, dazu den nicht gemessenen Rest. Mit den Chips wechselst du auf ein einzelnes Gerät (mit dem Haus als dünner Linie). Läuft ein Gerät mit Zyklen auffällig lange am Stück, wird der Zeitraum rot markiert. Es stehen die Minutenwerte der letzten 90 Tage zur Verfügung.

**Wasser & Zähler:** Der Reiter zeigt den Verbrauch eines Zählers pro Stunde aus der Langzeitstatistik von Home Assistant, dazu Tagessumme, 7-Tage-Schnitt und Nachtgrundlast. Mit *Zähler → Leck-Überwachung* meldet SOLASI einen Verdacht, wenn zwischen 00 und 05 Uhr in jeder Stunde mehr als der Grenzwert (Liter pro Stunde) fließt. Das funktioniert für Zähler in m³ oder Liter.

**Statistik** (Zeitraum, Kennzahlen, Diagramm) fest. Mit den Pfeilen verschiebst du einen Block, mit dem Haken blendest du ihn aus. Die Anordnung wird mit *Speichern* abgelegt und gilt auf allen Geräten. *Standard wiederherstellen* setzt sie zurück. Falls die Seite beim Scrollen von allein springt: *Einstellungen → Darstellung → Sprung-Diagnose* einschalten, dann erscheint unten links, was sich verschiebt.

Auf breiten Bildschirmen verteilt SOLASI die Blöcke in der gewählten Reihenfolge auf zwei Spalten, am Handy stehen sie untereinander.

## Dashboard-Karte

SOLASI installiert beim Start die Karte `solasi-card` und trägt sie als Dashboard-Ressource ein. Unter **System → Dashboard-Karte** siehst du den Stand und findest bei Bedarf die manuelle Anleitung.

Alle Optionen lassen sich auch im visuellen Editor einstellen, die Reihenfolge der Blöcke mit Pfeilen unter den Schaltern. Ein Block, der nicht in `order` steht, kommt in Standardreihenfolge hinten dran; ausgeblendet wird weiter mit den `show_*`-Optionen. Der Not-Aus-Knopf erscheint nur, wenn der Schalter *Not-Aus* existiert, also mit MQTT.

Karte hinzufügen: Dashboard bearbeiten → *Karte hinzufügen* → **SOLASI** wählen, oder „Manuell“:

```yaml
type: custom:solasi-card
entity: sensor.solasi        # optional
title: SOLASI                # optional, "" blendet den Titel aus
show_headline: true          # Klartext-Überschrift
show_batteries: true         # Ladestand je Speicher
show_surplus: true           # Überschuss und Verbraucher
show_tags: true              # Eco, Zähler, Sollwert
size: large                  # large oder compact (vier Kacheln, ohne Diagramm)
show_meters: true            # Reihe mit Tagesverbrauch und Zählern ganz oben
meters_layout: big           # big (große Kachel links) oder even (alle gleich groß)
meters_order: []              # Reihenfolge der Zählerkacheln, leer = wie im Add-on
order: [meters, headline, flow, trend, batteries, surplus, tags]   # Reihenfolge der Blöcke (Standard wie hier)
show_trend: true             # Verlauf der letzten 24 Stunden
show_kill: true              # Not-Aus-Knopf mit Rückfrage (benötigt MQTT)
tap_open: true               # Antippen öffnet SOLASI
accent: ""                   # Akzentfarbe, z. B. "#3F5BD8"
```

**Entitäten für eigene Karten, Verläufe und Automationen:** `sensor.solasi` (Status, alle Werte als Attribute), `sensor.solasi_pv_power`, `sensor.solasi_house_power`, `sensor.solasi_battery_power`
(+ entlädt, − lädt), `sensor.solasi_target_power`, `sensor.solasi_surplus_power`, `sensor.solasi_base_load`. Mit einem MQTT-Broker ersetzt SOLASI sie durch feste Entitäten (siehe unten); ohne Broker sind es einfache Sensoren, die nach einem Neustart von Home Assistant sofort neu angelegt werden.

**Klappt die automatische Installation nicht?** Kopiere `solasi-card.js` nach `/config/www/solasi/` und trage unter *Einstellungen → Dashboards → ⋮ → Ressourcen* die URL `/local/solasi/solasi-card.js` als JavaScript-Modul ein
(dafür den erweiterten Modus im Benutzerprofil einschalten). Wurde der Ordner `www` neu angelegt, starte Home Assistant einmal neu.

## Feste Entitäten und Energie-Dashboard (MQTT)

Mit einem MQTT-Broker (am einfachsten das Add-on **Mosquitto broker**) legt SOLASI echte Entitäten in Home Assistant an. Sie bleiben nach einem Neustart erhalten, erscheinen in der Entitäten-Verwaltung, haben einen Verlauf und lassen sich im **Energie-Dashboard** verwenden.

**Einrichtung:** Mosquitto-Add-on installieren und starten, die MQTT-Integration bestätigen, SOLASI neu starten. Mehr ist nicht nötig, SOLASI findet den Broker selbst. Unter **System → Entitäten (MQTT)** siehst du, ob die Verbindung steht. Einen eigenen Broker trägst du dort ebenfalls ein.

Alle Entitäten gehören zum Gerät **SOLASI** (*Einstellungen → Geräte & Dienste → MQTT*):

| Art | Entitäten |
|---|---|
| Leistung (W) | Solarleistung, Hausverbrauch, Speicherleistung (+ entlädt, − lädt), Netzleistung (+ Bezug), Sollwert, Überschuss, Grundlast (gelernt) |
| Ladestand | Durchschnitt aller Speicher (%) |
| Energiezähler (kWh) | Solarertrag, Hausverbrauch, Netzbezug, Einspeisung, Speicher geladen, Speicher entladen. Sie zählen dauerhaft weiter und passen direkt ins Energie-Dashboard |
| Schalter | **Regelung**, **Testmodus**, **Not-Aus**. Damit schaltest du SOLASI auch aus Automationen, Szenen und Sprachassistenten |
| Hinweise | Zustand, Zählerproblem, Eco-Modus aktiv |

*Energie-Dashboard:* Unter *Einstellungen → Dashboards → Energie* kannst du Netzbezug, Einspeisung, Solarertrag und den Speicher (geladen/entladen) mit diesen Zählern verknüpfen. Die Zähler beginnen bei 0, sobald SOLASI sie das erste Mal liefert.

**Ohne MQTT** arbeitet SOLASI unverändert weiter: Die Karte, der Wächter und alle Funktionen laufen, und die Werte stehen als einfache Sensoren (`sensor.solasi_pv_power` usw.) bereit. Diese Sensoren sind nicht in der Entitäten-Verwaltung und fehlen nach einem Neustart von Home Assistant kurz. Sobald MQTT verbunden ist, werden sie durch die festen Entitäten ersetzt.

**Not-Aus als Schalter:** *An* stoppt SOLASI und gibt die Speicher frei, *Aus* setzt die Regelung fort. Der Zustand bleibt auch nach einem Neustart erhalten.

## Sicherung der Einstellungen

Unter *Einstellungen → Sicherheit & Meldungen → Sicherung der Einstellungen* lädst du alle Einstellungen als Datei herunter und spielst sie bei Bedarf wieder ein, zum Beispiel für eine neue Installation.
Die Einstellungen sind außerdem Teil der Home-Assistant-Backups.

## Häufige Fragen und Fehlersuche

**Kann ich SOLASI ausprobieren, ohne dass etwas passiert?**
Ja, mit dem **Testmodus**. SOLASI rechnet dann alles durch und schreibt ins Protokoll, was es senden würde, sendet aber nichts.

**Wie stoppe ich SOLASI schnell?**
Mit dem **⛔ Not-Aus** oben. Der Speicher geht auf 0 W und in den Rückfall-Modus. Mit **▶ Fortsetzen** läuft SOLASI weiter.

**Der Speicher zeigt „Leistung nicht verfügbar“.**
Das ist normal, solange er nicht im Modus für externe Steuerung ist. Sobald SOLASI live steuert, schaltet es ihn um. Im Testmodus bleibt der Zustand, wie er ist.

**SOLASI regelt nicht, der Sollwert bleibt 0 W.**
Prüfe der Reihe nach: Ist **Regelung** eingeschaltet? Ist der **Testmodus** noch an? Steht oben **Gestoppt**? Liegt der Netzbezug unter der Einschaltschwelle (voreingestellt 120 W)?
Ist der Ladestand unter dem Minimum oder greift der Eco-Modus? Der **Selbsttest** zeigt Fehler in der Einrichtung.

**„Solar“ zeigt „–“.**
Der gewählte PV-Sensor liefert gerade keinen Wert oder ist falsch gewählt. Vergleiche in der Sensorliste des Geräts mit der Hersteller-App.

**Hausverbrauch oder Speicherleistung weichen von der Hersteller-App ab.**
Öffne *System → Selbsttest → Energiebilanz* und prüfe Sensorauswahl und **Messart**. Kleine Abweichungen entstehen, weil Zähler und Speicher in unterschiedlichen Takten messen.

**Der Modus springt in der Hersteller-App immer wieder zurück.**
Das ist gewollt: SOLASI hält den Speicher im Modus für externe Steuerung. Nimm zum Umstellen vorher den **Not-Aus**, oder schalte unter *Regelung → Funktionen* „Externe Steuerung automatisch einschalten“ aus.

**Was passiert bei einem Neustart von Home Assistant oder SOLASI?**
SOLASI macht danach weiter. Ein gesetzter Not-Aus bleibt bestehen. Beim Beenden gibt SOLASI die Speicher frei, bei einem plötzlichen Absturz greift der Wächter.

**Kann ich Speicher verschiedener Hersteller mischen?**
Ja, jeder Speicher hat seinen eigenen Typ. SOLASI verteilt den Sollwert auf beide.

**Nach einem Update sieht die Oberfläche alt aus.**
Lade die Seite neu (`Strg + Umschalt + R`, auf dem Mac `Cmd + Umschalt + R`).

**Wo liegen meine Daten?**
Einstellungen, Statistik und gelernte Werte liegen im Datenordner des Add-ons und sind Teil der Home-Assistant-Backups.

**Ich habe einen Fehler gefunden oder eine Idee.**
Melde dich unter [github.com/Codegulasch/solasi/issues](https://github.com/Codegulasch/solasi/issues/new/choose). Bitte hänge Selbsttest und Protokoll an, aber keine Zugangsdaten.

## Datenschutz und Haftung

SOLASI läuft lokal und spricht nur mit deinem Home Assistant. Es gibt keine Cloud, kein Konto und keine Datenübertragung an Dritte.

Die Software steuert Hardware und wird **ohne Gewähr** bereitgestellt. Du nutzt sie auf eigene Verantwortung. Beachte die Einspeisegrenzen deiner Anlage, die Anmeldepflichten und die Vorgaben deines Netzbetreibers sowie die Hinweise deines Speicherherstellers.
SOLASI ist ein unabhängiges Projekt und steht in keiner Verbindung zu SolarAssistant (solar-assistant.io), zu Anker oder zu anderen Herstellern.

**Speicher in Wartung oder deaktiviert:** Soll an der Anlage etwas umgebaut werden, stellst du den Speicher unter *Einrichtung* bei „Betrieb“ auf **Wartung** (ausgegraut, wird nicht gesteuert und nicht geprüft) oder **Deaktiviert** (ausgeblendet, wird ignoriert). Dasselbe geht über die Home-Assistant-Entität „… Betrieb“. SOLASI gibt den Speicher dabei an sein eigenes Regelverhalten zurück (der Rückfall-Modus muss dafür eingetragen sein). Antwortet der Ladestand eines Speichers 2 Minuten lang nicht, geht er automatisch in Wartung und kommt von selbst wieder zurück (*Sicherheit → Nicht erreichbare Speicher automatisch in Wartung*).

**Vergleich mit gestern:** Unter *Zähler* stellst du ein, ob die Heute-Kacheln eine Zeile mit gestern zeigen: bis zur gleichen Uhrzeit, ganzer Tag oder aus. In der Karte überschreibt `meters_compare` (auto, same, full, off) das. Am ersten Tag nach der Installation fehlen die Stundenstände von gestern, dann steht dort der ganze Tag oder nichts.

**Dashboard-Karte im Add-on einstellen:** *Einstellungen → Darstellung → Dashboard-Karte* gilt für alle Karten. Optionen in der Karte selbst (YAML) gehen vor. Der Energiefluss hat dort eine eigene Gruppe mit Größe (`flow_size`), Vorlage, Kacheln und Reihenfolge. Auf breiten Anzeigen wächst der Energiefluss mit und rückt die Kacheln auseinander.



## Neu in 2.0

**Modi:** Oben auf der Übersicht wechselst du mit einem Tipp zwischen Ausgewogen, Autark, Akku schonen, Urlaub und Notfall. Unter Einstellungen → Ziele stellst du eigene Regler ein; die berechneten Werte siehst du dort in einer Tabelle und kannst jeden von Hand ändern.

**Automatik:** Unter Betrieb → Automatik legst du Regeln an. Meldungen gehen an den Dienst aus Sicherheit & Meldungen. Der Wochenbericht kommt montags um 8 Uhr.

**Konten und eigener Port:** Unter Einstellungen → Konten & Zugang legst du Konten an. Um SOLASI ohne Home Assistant zu öffnen, trägst du in der Add-on-Konfiguration unter Netzwerk bei „8100/tcp“ einen Port ein. Ohne Konto ist der Port offen (jeder im Netzwerk darf alles bedienen); sobald du ein Konto anlegst, verlangt er eine Anmeldung. Nutze ihn nur im Heimnetz.

**Klassische Ansicht:** Wer die alte Menüführung möchte, schaltet sie unter Einstellungen → Ansicht ein.

**Modi:** Der aktive Modus steht oben in der Kopfzeile und auf der Dashboard-Karte. Unter Einstellungen → Ziele erklärt „So arbeitet SOLASI“, was jeder Modus bewirkt (Tabelle mit den berechneten Werten und den Formeln). Modi setzen nur Grenzen: Entladen bis X %, Laden bis Y %. SOLASI lädt nie aktiv aus dem Netz, sondern nur aus Überschuss.

**Haus-Ansicht:** Einstellungen → Darstellung → Ansicht „Haus in Schrägansicht“. Die erste Solaranlage liegt auf dem Hausdach, weitere stehen vor dem Haus; Speicher sind Schränke vor dem Haus. Sie funktioniert für bis zu vier Speicher.

**Laden aus dem Netz:** Unter Betrieb → Laden legst du Ziel, Gesamtleistung, Speicher und Reihenfolge fest und startest den Auftrag. SOLASI lädt dann mit der „max. Laden“-Leistung der Speicher (begrenzt durch deine Gesamtleistung und – wenn bei den Phasen eine Sicherung eingetragen ist – durch die Einspeise-Phase), hebt dafür die Ladeobergrenze an und beendet den Auftrag am Ziel, nach der Höchstdauer, bei Not-Aus oder wenn der Ladestand 20 Minuten nicht steigt. Danach gilt wieder der normale Modus. Der Strom kommt aus dem Netz und kostet. Dieselbe Aktion gibt es in der Automatik („lade die Akkus aus dem Netz“). Einen Preissensor / dynamischen Tarif gibt es noch nicht.

**Lokales Update (Beta):** Unter System → *Update (Beta)* (im Experten-Modus sichtbar) lädst du das Repo-Zip hoch und SOLASI spielt es ein, ohne dass du es auf GitHub veröffentlichen musst. SOLASI prüft die Datei, entpackt den Code in seinen Datenordner und startet neu. Stürzt der neue Stand in der ersten Minute ab, geht SOLASI von allein auf den Stand im Add-on zurück; mit den Knöpfen unten auf der Seite kannst du auch von Hand zurückgehen oder den Vorgänger wiederherstellen. Die Versionsnummer in der Zip muss höher sein als die im Add-on installierte. Nicht ersetzbar sind `config.yaml`, das Dockerfile und Python-Pakete – dafür braucht es ein normales Add-on-Update. Einspielen ist nur über die Home-Assistant-Oberfläche möglich, nicht über den direkten Port. Wer Code hochladen kann, steuert SOLASI vollständig; lade nur Dateien hoch, denen du vertraust.

**Entladesperre:** Unter Betrieb → Laden sperrst du einzelne Speicher gegen Entladen (bis Uhrzeit oder bis zur Freigabe). Die Solarleistung der Module geht trotzdem ins Haus, aus der Batterie kommt nichts. Beim Laden-Auftrag kannst du außerdem festlegen, dass währenddessen nicht entladen wird und dass die Speicher danach gesperrt bleiben. Die Leistung im Auftrag meint den Netzanteil; bei Anker kommt die Solar-Ladung zusätzlich dazu.

**Phasen:** Unter Betrieb → Phasen schaltest du die Auswertung ein und ordnest jeder Phase ihre Sensoren zu („Vorschläge übernehmen“ rät die Zuordnung aus den Namen). SOLASI zeigt Leistung je Phase, Schieflast und – wenn du deine Sicherung einträgst – die Auslastung. Die Einspeise-Phase erkennt SOLASI passiv: Es vergleicht, auf welcher Phase der Netzbezug sinkt, wenn die Speicher mehr abgeben. Dafür braucht es einige Leistungsänderungen (etwa 12), das ergibt sich im normalen Betrieb. Bei Fehlern kannst du die Phase von Hand festlegen.

**Stromfresser:** Unter Auswertung → Stromfresser trägst du Messsteckdosen (Shelly, LSC …) über ihren Leistungssensor ein. SOLASI zeichnet ab dann alle 10 Sekunden auf (10-s-Werte 48 Stunden, Minutenwerte 90 Tage) und zeigt eine Rangliste mit kWh, Anteil am Haus, €/Jahr und Standby; der Rest ist „nicht gemessen“. Filter: Zeitraum, Tageszeit (auch über Mitternacht) und Wochentage. Die Leistungskurve gibt es in 10 s, 1 min und 15 min, mit Vergleich zu gestern. Es gibt keine Daten rückwirkend. Wird ein Gerät entfernt, werden seine Aufzeichnungen gelöscht.
