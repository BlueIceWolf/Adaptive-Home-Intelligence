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
- [ ] **Status:** Sieben Sensoren und zwei Binärsensoren vorhanden; Versionen `0.1.0-alpha.1`, Protokoll `1.0`, verbunden/authentifiziert/kompatibel. Keine Zugangsdaten in Attributen oder Diagnoseexport.
- [ ] **HA-Neustart:** Verbindung ohne neue Kopplung wiederhergestellt; private Kopplungsdatei bleibt vorhanden.
- [ ] **Engine-Neustart:** ID, Zertifikat und Schlüssel bleiben erhalten; Wiederverbindung mit deaktivierter Kopplung.
- [ ] **Ausfall:** Engine stoppen oder Netzwerk gezielt unterbrechen; Status wird nicht verfügbar. Wiederherstellen und automatische Verbindung kontrollieren. Bestehende Automationen müssen unberührt bleiben.
- [ ] **Unterbrochene Einrichtung:** Verbindung während der Kopplung trennen; neu starten und denselben Vorgang fortsetzen. Bei abgelaufener Freigabe wird ein frischer Administratorcode verlangt. Nicht blind Journale oder Schlüsseldateien löschen.
- [ ] **Administrator-Reparatur:** Frische Freigabe und explizite Neukonfiguration testen; falscher Fingerprint abgewiesen, alter Schlüssel nach erfolgreicher Ersetzung ungültig. Neue Adresse allein ändert keine Zertifikatstrust.
- [ ] **Entfernen/erneut einrichten:** Integration bei laufender Engine entfernen, entfernten Widerruf prüfen, anschließend bewusst neu koppeln. Offline-Entfernen gesondert testen: unvollständiger Widerruf muss erkennbar bleiben und nach Wiederverbindung erledigt werden.
- [ ] **Protokolle:** Keine permanenten Schlüssel, privaten TLS-Schlüssel, Administratorcodes oder Supervisor-Tokens. Nur bereinigte Nachweise teilen.
- [ ] **Abschluss:** Ergebnisse/offene Fehler notieren. Erst nach realem erfolgreichen Lauf als HA-OS-Abnahme kennzeichnen; vor endgültiger Deinstallation beide Seiten sichern.
