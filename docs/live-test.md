# Erster Live-Test – Checkliste für den Projektinhaber

Nur auf der vorgesehenen Testinstallation ausführen. Erprobungsumfang: technische Verbindung und Statusanzeige, keine KI, keine Bewohnerdaten und keine Gerätesteuerung. HA OS/Core/Supervisor-Version, Architektur, Commit, Paket-Prüfsummen und Image-Digest notieren.

Bereits automatisiert geprüft: produktiver Core-Kopplungsclient und Engine-Server über echtes HTTPS, persistente Wiederaufnahme bei verlorenen Antworten/Schreibfehlern/Neustarts, Rotation, Widerruf, Zertifikatsprüfung und Paketstruktur. Noch vor Ort zu prüfen: alle folgenden HA-Oberflächen-, HACS-, App- und Lifecycle-Schritte. Die automatisierten Tests ersetzen diese Abnahme nicht.

- [ ] **Freigabe/Build:** Bestehenden manuellen Build freigeben, Ergebnisse einschließlich voller Linux-Tests und Container-Smoke prüfen. Getestetes Image und passende ZIPs nach gesonderter Freigabe bereitstellen. Keine ungeprüfte Veröffentlichung.
- [ ] **Sicherung:** HA-Konfiguration einschließlich `.storage` sichern; separate Testumgebung und passende Architektur bestätigen.
- [ ] **Repository hinzufügen:** App-Repository gemäß [Installation](installation.md) hinzufügen. Bei Branch-Test die URL während des gesamten Tests beibehalten.
- [ ] **App installieren/starten:** Image-Digest prüfen, automatischen Start einschalten; Engine gesund, keine zusätzlichen HA-API-/Host-Rechte.
- [ ] **Integration installieren:** Manuelles versioniertes ZIP nach `/config` entpacken oder den vorbereiteten HACS-Weg mit veröffentlichtem Prerelease verwenden; HA neu starten.
- [ ] **Erkennung:** Entdeckte Engine wird angeboten; URL/ID übernommen. Manuelle HTTPS-Verbindung als Alternative testen. Keine doppelten Einträge bei erneuter Erkennung.
- [ ] **Koppeln:** Frischen zufälligen Code im geschützten App-Feld setzen, Kopplung aktivieren/starten; Fingerprint aus vertrauenswürdigem Protokoll prüfen. Code im Core eingeben. Anschließend App-Kopplung deaktivieren und Code leeren.
- [ ] **Status:** Acht Sensoren und zwei Binärsensoren vorhanden; Core `0.1.0-alpha.4`, Engine `0.1.0-alpha.2`, Protokoll `1.0`, verbunden/authentifiziert/kompatibel. Keine Zugangsdaten in Attributen oder Diagnoseexport.
- [ ] **HA-Neustart:** Verbindung ohne neue Kopplung wiederhergestellt; private Kopplungsdatei bleibt vorhanden.
- [ ] **Engine-Neustart:** ID, Zertifikat und Schlüssel bleiben erhalten; Wiederverbindung mit deaktivierter Kopplung.
- [ ] **Ausfall:** Engine stoppen oder Netzwerk gezielt unterbrechen; Status wird nicht verfügbar. Wiederherstellen und automatische Verbindung kontrollieren. Bestehende Automationen müssen unberührt bleiben.
- [ ] **Unterbrochene Einrichtung:** Verbindung während der Kopplung trennen; neu starten und denselben Vorgang fortsetzen. Bei abgelaufener Freigabe wird ein frischer Administratorcode verlangt. Nicht blind Journale oder Schlüsseldateien löschen.
- [ ] **Administrator-Reparatur:** Frische Freigabe und explizite Neukonfiguration testen; falscher Fingerprint abgewiesen, alter Schlüssel nach erfolgreicher Ersetzung ungültig. Neue Adresse allein ändert keine Zertifikatstrust.
- [ ] **Entfernen/erneut einrichten:** Integration bei laufender Engine entfernen, entfernten Widerruf prüfen, anschließend bewusst neu koppeln. Offline-Entfernen gesondert testen: unvollständiger Widerruf muss erkennbar bleiben und nach Wiederverbindung erledigt werden.
- [ ] **Protokolle:** Keine permanenten Schlüssel, privaten TLS-Schlüssel, Administratorcodes oder Supervisor-Tokens. Nur bereinigte Nachweise teilen.
- [ ] **Abschluss:** Ergebnisse/offene Fehler notieren. Erst nach realem erfolgreichen Lauf als HA-OS-Abnahme kennzeichnen; vor endgültiger Deinstallation beide Seiten sichern.

## Guided sensor-selection acceptance (Core alpha.4)

- [ ] Opening integration options performs no metadata scan; declining scan consent preserves the previous selection.
- [ ] Approved search shows only power/energy device classes with supported units and explains suitability without guessing whole-home/PV scope. No sources are preselected.
- [ ] Choose one power and one energy source; cancelling before final confirmation leaves options unchanged.
- [ ] Confirm the exact sources. Energy selection status and counts reflect valid/unavailable readings; unrelated sensors are not observed.
- [ ] A changed unit/type, missing source and invalid numeric state are distinguished. Re-review changed sources explicitly.
- [ ] Change Engine address and restart/reload HA: approved scopes survive. No household readings/names appear in diagnostics.
- [ ] Explicitly revoke the selection: status becomes disabled and source subscriptions stop. Original HA sensors remain unchanged.

- [ ] Assign meanings explicitly for each chosen source; arbitrary role names are rejected and unassigned stays available. Confirm the meanings together with the selection.
- [ ] Before approving any sources, open the report: no readings or candidate scan occurs. After approval, only saved sources appear with current values, units and last HA report time.
- [ ] Refresh after a source becomes unavailable, changes unit, disappears or reports invalid text: per-source advice is clear; invalid raw text and unapproved sources never appear.
- [ ] Confirm that roles survive reload/address changes, old role-less selections remain usable, and previews do not add values to options/status attributes/diagnostics.
- [ ] Revoke observation and refresh a previously open report: no formerly approved source is read or displayed.

## Core Alpha 4 · vor Ort noch zu prüfen

- [ ] Als Admin AHI Energy öffnen, als normaler Nutzer Zugriff ausschließen. Auswahl aus Alpha 3 kontrollieren.
- [ ] Rollenhinweise prüfen, Quellen bewusst bestätigen. Originalwerte, Ausfall und Rückkehr nach fünf Sekunden vergleichen.
- [ ] Mögliche Überschneidung von Haus und Einzelgerät prüfen. Keine Summierung.
- [ ] Tagesvergleich nur am gewünschten Zähler freigeben. Beide Tage mit Recorder vergleichen, fehlende Statistik prüfen.
- [ ] Auswahl widerrufen, offene Ansicht und nach Neustart prüfen. Keine privaten Werte im Diagnoseexport.
