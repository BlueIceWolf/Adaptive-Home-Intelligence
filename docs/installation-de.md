# Adaptive Home Intelligence Core 0.1.0 Alpha 4 installieren

[English instructions](installation.md) · [Experimentelle Vorabversion](https://github.com/BlueIceWolf/Adaptive-Home-Intelligence/releases/tag/v0.1.0-alpha.4) · [Live-Checkliste](live-test.md)

Diese experimentelle Alpha beobachtet die Verbindung und optional freigegebene Energiequellen. Sie steuert keine Geräte, verändert keine Automationen, erstellt keine Bewohnerprofile und benötigt kein KI-Modell. Private Haushaltsdaten werden nicht an externe Anbieter übertragen. Die praktischen HA-, HACS- und Hardwaretests übernimmt der Projektinhaber; die Alpha ist nicht als produktionsreif freigegeben.

## AHI Energy · Live-Übersicht

Nach dem Core-Update Home Assistant neu starten und als Administrator **AHI Energy** in der Seitenleiste öffnen. Bei alten Texten die App vollständig schließen und wieder öffnen. Die Auswahl aus Alpha 3 bleibt erhalten. Bei einer neuen Auswahl alle gewünschten Quellen erneut bestätigen. Die Vorschläge zu fehlenden Messbereichen beziehen sich nur auf die Freigabe.

Die Ansicht aktualisiert sich alle fünf Sekunden. Jede Quelle bleibt getrennt. Hinweise markieren Ausfälle, unpassende Vorzeichen und mögliche Überschneidungen, etwa Hauszähler plus Einzelgerät. Ein Leistungssprung bedeutet mehr als das Fünffache des Medians der letzten sechs Anzeigen und mindestens 1 kW Zunahme im Betrag. Auch ein normaler Lastwechsel kann diesen Hinweis auslösen. Die sechs Anzeigen verbleiben nur im sichtbaren Panel.

Am gewünschten Energiezähler **Freigeben und vergleichen** wählen. Nur dieser Klick erlaubt eine einmalige lokale Recorder-Abfrage für diesen Zähler. Verglichen werden gestern und vorgestern nach HA-Ortszeit anhand der Änderung der HA-Statistiksummen, einschließlich des Ausgangswerts vor dem ersten Tag. Bei fehlenden Fünf-Minuten-Intervallen, fehlender Summenstatistik oder deaktiviertem Recorder gibt es keinen Vergleich. Die Bedeutung entspricht dem gewählten Zähler. PV-Erzeugung und Netzbezug sind kein Hausverbrauch. AHI legt keine eigene Historie an. **Ausblenden** löscht die Anzeige. Eine deaktivierte Auswahl verschwindet bei der nächsten Aktualisierung. Die praktische Prüfung auf HA OS steht aus.

## Geführte Auswahl von Energiesensoren

Core 0.1.0-alpha.4 funktioniert mit der vorhandenen Engine 0.1.0-alpha.2. Für diese Funktion sind kein Engine-Update und keine neue Kopplung nötig. Core in HACS auf `v0.1.0-alpha.4` aktualisieren und HA neu starten. Vorher die HA-Konfiguration sichern.

In den Optionen der AHI-Integration **Geeignete Energiesensoren finden** wählen und zunächst die lokale Metadatensuche freigeben. AHI schlägt Quellen anhand ihrer ausdrücklichen Geräteklasse und unterstützten Einheit vor. Messwerte werden dafür nicht verwendet; Namen liefern lediglich unverbindliche Rollenvorschläge. Die Liste erklärt die beiden Kategorien, zeigt höchstens 200 Kandidaten und wählt nichts vor. Für den ersten Test möglichst einen Leistungssensor und einen Energiezähler wählen (höchstens 16 Quellen). Danach pro Quelle ihre Bedeutung selbst wählen: Hausverbrauch, Netzbezug, Einspeisung, bidirektionaler Netzaustausch, PV-Erzeugung, Einzelgerät oder ausdrücklich unklar. AHI übernimmt keine Rolle automatisch. Anschließend die genaue Auswahl einschließlich Rollen gesondert bestätigen.

Die Entität **Energie-Sensorauswahl** zeigt Deaktiviert, Bereit, Teilweise verfügbar, Keine gültigen Messwerte oder Ungültige Auswahl. Ihre Attribute unterscheiden ausgewählte, gültige, fehlende, nicht verfügbare, geänderte und ungültige Quellen. Geänderte Geräteklassen oder Einheiten erfordern eine erneute Prüfung. Unbekannte Werte werden nicht zu null. Nur die bestätigten Messwerte werden lokal geprüft; keine Haushaltsdaten gehen an Engine oder externe Dienste. Diagnose und Statusattribute enthalten nur Anzahlen. Summierung überlappender Zähler, KI, eine eigene Messwerthistorie und Gerätesteuerung sind nicht Bestandteil dieser Funktion.

Mit **Energiebeobachtung deaktivieren** und einer Bestätigung die Freigabe widerrufen. Die ursprünglichen HA-Sensoren werden nicht verändert. Jede neue Suche erfordert erneut eine Freigabe; eine vorhandene Auswahl bleibt bis zum bestätigten Ersatz oder Widerruf aktiv. Umbenannte oder entfernte Quellen erfordern eine Prüfung der Auswahl. Die HA-Konfigurationssicherung enthält die freigegebenen Entity-IDs, Geräteklassen, Einheiten und bestätigten Rollen. Bereits vorhandene Auswahlen ohne Rolle bleiben gültig und gelten als nicht zugeordnet.

Nach der Freigabe die Integrationsoptionen erneut öffnen und **Messwertvorschau und Prüfbericht** wählen. Nur gespeicherte Freigaben werden gelesen; eine noch nicht bestätigte Auswahl erscheint dort nicht. Der Bericht zeigt je Quelle den aktuellen Zahlenwert, die freigegebene Einheit, die bestätigte Bedeutung, die letzte HA-Meldung in UTC sowie Prüfergebnis und nächsten Schritt. Mit **Aktualisieren** einen neuen Schnappschuss anfordern. Bei geänderten Einheiten wird die Abweichung angezeigt, aber kein Messwert unter der alten Freigabe gelesen. Ungültige Rohtexte werden nicht in die Vorschau übernommen.

Die letzte HA-Meldung ist nicht zwingend der Messzeitpunkt des Geräts: Manche Quellintegrationen melden unveränderte Werte nicht erneut. Ein alter Zeitstempel allein erzeugt deshalb keine Störungsmeldung. Die Prüfung beurteilt Verfügbarkeit, Metadaten und endliche Zahlenwerte, nicht die physikalische Messgenauigkeit. Werte werden einzeln angezeigt und nicht addiert. Vorschauwerte bleiben im flüchtigen Optionsdialog und werden nicht in Konfiguration, Statusattribute oder Diagnose geschrieben.

Die praktische UI-Abnahme dieses neuen Ablaufs erfolgt noch durch den Projektinhaber. Alte Testergebnisse von alpha.2 bestätigen diese neue Funktion nicht.

## Voraussetzungen

Home Assistant Core ab 2026.10.4; für die App zusätzlich HA OS/Supervisor. Unterstützte Architekturen: AMD64 und ARM64/AArch64. HACS ist optional; die manuelle ZIP-Installation bleibt verfügbar. Vorher HA sichern und zunächst auf der vorgesehenen Testinstallation arbeiten.

- App-Repository: `https://github.com/BlueIceWolf/Adaptive-Home-Intelligence`
- Benutzerdefiniertes HACS-Repository: `https://github.com/BlueIceWolf/Adaptive-Home-Intelligence`, Kategorie **Integration**
- Engine-Image: `ghcr.io/blueicewolf/ahi-engine:0.1.0-alpha.2`
- Installationsdateien und SHA-256-Prüfsummen: [Release v0.1.0-alpha.4](https://github.com/BlueIceWolf/Adaptive-Home-Intelligence/releases/tag/v0.1.0-alpha.4)

## Update von 0.1.0-alpha.1

Im App-Bereich nach Updates suchen, **AHI Engine 0.1.0-alpha.2** aktualisieren und starten. Diese Version behebt den Startabbruch beim Lesen der privaten Supervisor-Konfiguration. Vorhandene App-Daten beibehalten; eine Deinstallation ist nicht erforderlich. Falls die Integration bereits installiert ist, in HACS auf `v0.1.0-alpha.4` aktualisieren und HA neu starten. Das Protokoll bleibt 1.0, Kopplung und Identität bleiben erhalten. Anschließend den Verbindungsstatus kontrollieren.

## Erstinstallation

1. [App-Repository hinzufügen](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FBlueIceWolf%2FAdaptive-Home-Intelligence). Alternativ unter Einstellungen > Apps > App installieren > Repositories die oben genannte URL eintragen. Diese URL während der Installation beibehalten; eine Branch-URL erzeugt ein anderes Supervisor-Repository.
2. **AHI Engine** installieren, automatischen Start einschalten und starten. Host-Netzwerk, privilegierten Modus und HA-API-Zugriff nicht einschalten. Den erfolgreichen Start kontrollieren.
3. [Repository in HACS öffnen](https://my.home-assistant.io/redirect/hacs_repository/?owner=BlueIceWolf&repository=Adaptive-Home-Intelligence&category=integration) oder in HACS als benutzerdefiniertes Repository der Kategorie Integration hinzufügen. Vorabversionen anzeigen und `v0.1.0-alpha.4` wählen. HACS installiert `adaptive_home_intelligence-hacs.zip`. Je nach HA-Version heißt der Bereich Marketplace.
4. Nach der Installation Home Assistant neu starten.
5. [Integration hinzufügen](https://my.home-assistant.io/redirect/config_flow_start/?domain=adaptive_home_intelligence) oder die automatisch erkannte Engine unter Einstellungen > Geräte & Dienste auswählen. Fehlt die Erkennung, die manuelle HTTPS-Verbindung verwenden. Die App-Adresse aus den Supervisor-App-Informationen übernehmen; keine allgemeingültige interne Adresse voraussetzen.
6. In der Engine-App einen frischen zufälligen `pairing_code` im geschützten Feld setzen, möglichst mindestens 32 ASCII-Zeichen. `pairing_enabled` einschalten und Engine neu starten. Innerhalb von fünf Minuten den öffentlichen SHA-256-Fingerprint aus dem vertrauenswürdigen App-Protokoll im Core prüfen und den selbst gesetzten Administratorcode eingeben. Den permanenten 256-Bit-Schlüssel erzeugt und speichert Core automatisch – diesen Schlüssel niemals manuell kopieren.
7. Nach erfolgreicher Kopplung `pairing_enabled` ausschalten und den App-Code leeren. Weitere Neustarts verwenden die gespeicherte Kopplung. Administratorcodes und private Schlüssel erscheinen nicht im Systemprotokoll.
8. Die acht Sensoren und zwei Binärsensoren prüfen: Core `0.1.0-alpha.4`, Engine `0.1.0-alpha.2`, Protokoll `1.0`, verbunden/kompatibel sowie erreichbar/authentifiziert. Der letzte Fehler darf leer sein. Danach die [Live-Checkliste](live-test.md) für Neustarts, Verbindungsabbruch, Diagnose und Entkopplung durchführen.

Die Direktlinks verwenden den offiziellen Dienst My Home Assistant; dort wird die eigene HA-Adresse gewählt. Sie schaffen keinen Fernzugriff. Falls ein Link in der eingesetzten Version nicht verfügbar ist, die beschriebenen Menüpunkte verwenden.

## Manuelle Installation statt HACS

[`adaptive_home_intelligence-0.1.0-alpha.4.zip`](https://github.com/BlueIceWolf/Adaptive-Home-Intelligence/releases/download/v0.1.0-alpha.4/adaptive_home_intelligence-0.1.0-alpha.4.zip) und die zugehörige `.sha256`-Datei herunterladen. Unter Windows `Get-FileHash DATEI.zip -Algorithm SHA256`, unter Linux `sha256sum --check DATEI.sha256` verwenden. Das versionierte ZIP nach `/config` entpacken; der Pfad muss `/config/custom_components/adaptive_home_intelligence/manifest.json` ergeben. Anschließend HA neu starten.

Das flache `adaptive_home_intelligence-hacs.zip` ist ausschließlich für HACS gedacht und darf nicht direkt nach `/config` entpackt werden.

## Wiederaufnahme, Wiederherstellung und Entfernen

Ein abgebrochener Kopplungsvorgang bleibt im privaten Journal `/config/.storage/adaptive_home_intelligence.pairings` erhalten. Bei einem vorhandenen Eintrag wird er nach Wiederverbindung fortgesetzt. Wurde der Eintrag selbst nicht mehr gespeichert, dieselbe Engine mit geprüftem Fingerprint erneut hinzufügen; bei bereits autorisiertem Vorgang kann der Administratorcode entfallen. Abgelaufene Vorgänge benötigen eine frische Freigabe. Das Journal nicht löschen, um einen Fehler zu umgehen.

Bei geändertem Zertifikat oder Adresse den expliziten Neukonfigurations-/Reauthentifizierungsweg verwenden, die Gegenstelle erneut vertrauenswürdig prüfen und gegebenenfalls einen frischen Code eingeben. Ein erfolgreich ersetzter Schlüssel macht den vorherigen ungültig. Eine andere Protokoll-Hauptversion wird sicher abgewiesen; es gibt keinen HTTP-Fallback.

Zum Entfernen zuerst die Integration bei laufender Engine in HA entfernen, erst danach Integrationsdateien oder App deinstallieren. Ist Engine offline, kann der entfernte Schlüssel noch nicht widerrufen werden. Engine bis zur Wiederaufnahme der protokollierten Bereinigung beziehungsweise einer ausdrücklichen Administrator-Reparatur ausgeschaltet lassen. Unvollständige Entkopplung wird nicht als Erfolg gemeldet.

HA-Konfiguration einschließlich des privaten `.storage`-Journals und das vollständige Engine-Datenverzeichnis `/data` gemeinsam sichern und als Zugangsdaten schützen. Passende Sicherungen mit deaktivierter Kopplung wiederherstellen; ID, Fingerprint und Verbindung prüfen. Zwei wiederhergestellte Engines mit derselben Identität nicht gleichzeitig betreiben. Core und Engine sind bei kompatiblem Protokoll unabhängig aktualisierbar; alte Engine-Datenformate werden vorwärts migriert und dürfen nicht ohne passende Sicherung zurückgestuft werden.

## Eigenständiger Docker-Container

Nach Veröffentlichung `docker pull ghcr.io/blueicewolf/ahi-engine:0.1.0-alpha.2` verwenden. Das Multiarch-Image wählt die passende Architektur. Ein benanntes Volume nach `/data` einbinden und HTTPS nur an die gewünschte private Schnittstelle binden. Mit `AHI_PAIRING_ENABLED=true` wird ohne vorgegebenen Code ein temporärer Code ausschließlich in `/data/pairing_authorization.json` gespeichert; vertrauenswürdig lokal auslesen und nicht teilen. Nach der Kopplung mit demselben Volume und deaktivierter Kopplung neu erstellen. Die ausführlichen Docker- und Sicherungsschritte stehen in der [englischen Anleitung](installation.md#standalone-docker).

## Bekannte Einschränkungen

Keine KI-, Lern- oder Automatisierungsfunktionen; nur Statusbeobachtung. Praktische HA-OS-/HACS-Installation, reale Stromausfälle, native ARM64-Hardware und das Verhalten neuerer HA-Versionen werden anhand der Live-Checkliste geprüft. Bestehende Smart-Home-Funktionen bleiben unabhängig. Bei Fehlern nicht die TLS-Prüfung oder Sicherheitsberechtigungen abschwächen, sondern bereinigte Protokolle und Versionsangaben melden.
