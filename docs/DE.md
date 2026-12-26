# HAVEN-Multicast auf einem UniFi-Gateway

[Übersicht](../README.md) · [Testprotokoll](TESTING.md) · [Konfiguration](DESIGN.md) · [Releases](https://github.com/vh2002/HAVEN-Multicast/releases)

Home Assistant läuft im Server-VLAN, die Lampen sind im IoT-VLAN. Trotz aktivierter LAN-Steuerung findet die Integration „Govee lights local“ die Lampe nicht. In dieser Konstellation lohnt es sich, die Multicast-Anfrage auf beiden Seiten des Gateways zu beobachten.

HAVEN-Multicast richtet eine statische IPv4-Multicast-Route für einen bestimmten Sender und eine bestimmte Gruppe ein. Die Weiterleitung übernimmt der Linux-Kernel. Der Python-Prozess hält die Route aktiv. Die Anwendung benötigt weder eine Cloud noch ein Python-Paket aus dem Internet.

> [!WARNING]
> **Eigenständiges, experimentelles Community-Projekt.** Keine Verbindung zu Ubiquiti und kein Herstellersupport für dieses Projekt. Fehler können den Netzwerkzugriff unterbrechen, VLAN-Grenzen aufweichen und IPTV beeinträchtigen. Die Nutzung erfolgt auf eigenes Risiko. Die Software wird ohne Gewährleistung bereitgestellt. Soweit gesetzlich zulässig, haften die Autoren und Mitwirkenden nicht für Schäden, Ausfallzeiten, Datenverlust oder den Verlust des Zugangs. Zwingende gesetzliche Ansprüche bleiben unberührt. Es gilt die [MIT-Lizenz](../LICENSE).

Vorher die [Gerätebedingungen](https://ui.com/eula/) und [Hinweise zu SSH](https://help.ui.com/hc/en-us/articles/204909374-Connecting-to-UniFi-with-Debug-Tools-SSH) prüfen. Eigene Systemdienste können Auswirkungen auf Support und Herstellergarantie haben. Nur mit entsprechender Berechtigung, aktueller Sicherung, lokalem Wiederherstellungszugang und Wartungsfenster einsetzen.

## Was wurde getestet?

| Test | Ergebnis |
| --- | --- |
| Ursprünglicher HAVEN-Prototyp auf einem Cloud Gateway Ultra (UCG-Ultra), Konsolen-Firmware 6.0.19 | Govee H6076 im anderen VLAN gefunden, Anfrage und Antwort beobachtet |
| Neustart des ursprünglichen Dienstes | Route anschließend wieder vorhanden |
| Normaler Neustart der Konsole mit dem Prototyp | Dienst automatisch gestartet, Route anschließend vorhanden |
| Öffentliche Fassung auf einer Linux-Test-VM | Paketweg, TTL, Auswahl des Senders, Rückweg, Installation, Dienstneustart, Rückbau und Wiederherstellung automatisiert geprüft |
| Exakt diese öffentliche Fassung auf dem genannten Gerät | Noch kein erneuter Hardwaretest |
| **Update der UCG-Konsole bzw. von UniFi OS** | **Nicht getestet. Keine Zusage, dass die Installation erhalten bleibt.** |
| Separates Update der Network-Anwendung | Ebenfalls nicht getestet |

Die Unterschiede zwischen Prototyp und Veröffentlichung sind im [Testprotokoll](TESTING.md) dokumentiert. Ein normaler Neustart sagt wenig darüber aus, welche Dateien ein Update ersetzt.

## 1. Den Paketweg verstehen

Die Adressen und Bridge-Namen sind frei gewählte Beispiele. Prüfe deine tatsächlichen Schnittstellen. Die Nummer hinter `br` allein ist kein Beleg für die VLAN-Zuordnung.

```text
Home Assistant       Gateway mit Linux-Multicast-Route        IoT-Lampe
192.0.2.42     -->   br100                     br110   -->   198.51.100.8
                      TTL 2        ->          TTL 1
```

| Zweck | Quelle | Ziel | Zielport |
| --- | --- | --- | --- |
| Suche | Home Assistant, 192.0.2.42 | 239.255.255.250 über br100 nach br110 | UDP 4001 |
| Antwort | Lampe, 198.51.100.8 | Home Assistant, 192.0.2.42 | UDP 4002 |
| Steuerung | Home Assistant, 192.0.2.42 | Lampe, 198.51.100.8 | UDP 4003 |

Nur die erste Zeile braucht die Multicast-Route. Die beiden anderen Verbindungen laufen direkt per Unicast. Der Quellport der Antwort kann wechseln. Die Antwort auf die Gruppensuche wird unter Umständen als neue Verbindung behandelt.

**Die Route erfasst alle Ports desselben Senders an diese Gruppe.** Das betrifft beispielsweise auch SSDP auf UDP 1900. Begrenze die Weiterleitung zusätzlich über deine Firewall. Prüfe die passenden Quell- und Zielzonen, die Reihenfolge der Regeln und die Trefferzähler. Die Zieladresse der Suche ist die Multicast-Gruppe. Beschränke die Rückrichtung auf bekannte Lampen und den Zielport am Server. Keine pauschale VLAN-Freigabe oder WAN-Portweiterleitung. Falls du die gewünschte Trennung nicht verlässlich durchsetzen kannst, verzichte auf die Route.

Eine reine Firewall-Freigabe erzeugt keine Route. Der mDNS-Proxy kümmert sich um mDNS. IGMP-Snooping beeinflusst die Verteilung innerhalb eines VLANs. Hier geht es um IPv4-Multicast zwischen zwei gerouteten Netzen. Bei TTL 1 am Eingang erreicht die Anfrage das zweite Netz mit dieser Methode nicht.

## 2. Voraussetzungen prüfen

Benötigt werden Python 3, iproute2, IPv4-Multicast-Routing im Kernel, Zugriffsrechte für Raw-Sockets und bei dauerhafter Installation systemd, GNU-Werkzeuge und ein geschütztes `/data`. Die Bridge-Namen müssen dem Muster `br` mit anschließenden Ziffern entsprechen. Die IP-Adresse von Home Assistant sollte fest vergeben oder reserviert sein.

Die folgenden Befehle lesen den aktuellen Zustand aus.

```sh
ip -br -4 addr
ip -4 mroute show
cat /proc/net/ip_mr_vif
/usr/bin/python3 --version
systemctl cat haven-multicast.service
ls -ld /data /etc/systemd/system
```

Fehlt der HAVEN-Dienst vor der ersten Installation, ist das zu erwarten. Bei vorhandenen Multicast-Schnittstellen oder einem aktiven IGMP-Proxy, PIM-Dienst oder IPTV-Router zuerst klären, wer die Tabelle verwaltet. **Einen bestehenden Dienst nicht einfach abschalten.** Auch eine leere Tabelle garantiert keinen freien Socket.

Aktiviere die LAN-Steuerung in der Govee-App und starte die Suche über [Govee lights local](https://www.home-assistant.io/integrations/govee_light_local/). Öffne je eine Sitzung für die beiden Mitschnitte. Ersetze beide Bridge-Namen.

```sh
tcpdump -nvi br100 'udp and dst host 239.255.255.250 and dst port 4001'
tcpdump -nvi br110 'udp and (port 4001 or port 4002 or port 4003)'
```

- Am Eingang fehlt die Anfrage. Prüfe Sender, Container-Netz, ausgewählte Schnittstelle und Integration.
- Sie ist nur am Eingang sichtbar. Prüfe TTL, Routing und Firewall.
- Sie verlässt die IoT-Bridge, die Lampe antwortet aber nicht. Prüfe WLAN-Isolation, Multicast-Filter, IGMP und LAN-Steuerung.
- Die Antwort kommt nur auf der IoT-Seite an. Prüfe Unicast-Rückweg, Firewall und UDP 4002 auf dem Server.

## 3. Drei Minuten testen

Lade den Quellcode eines [Releases](https://github.com/vh2002/HAVEN-Multicast/releases) herunter. Prüfe die Dateien und `SHA256SUMS` vor dem ersten Start. Übertrage das geprüfte Verzeichnis sicher auf das Gateway. Verwende ein privates Verzeichnis unter Kontrolle des Administrators. Alle folgenden Befehle laufen dort. Vermeide unkontrollierte Shell-Pipelines aus dem Internet.

```sh
umask 077
cp routes.example.json routes.json
```

Unter Linux prüft `sha256sum -c SHA256SUMS` die vier Laufzeitdateien, am Mac `shasum -a 256 -c SHA256SUMS`. Vergleiche zusätzlich den SHA-256-Wert der Prüfsummendatei selbst mit dem Wert in den Release-Hinweisen. Ein Hash ersetzt keine Signatur.

Passe `routes.json` mit einem Editor an. `source` ist die beim Mitschnitt beobachtete IPv4-Adresse des Senders. `in` ist dessen Eingangs-Bridge. `out` enthält nur gewünschte Ausgangs-Bridges. Die Lampenadresse ist kein Feld der Multicast-Route.

```json
{
  "routes": [
    {
      "source": "192.0.2.42",
      "group": "239.255.255.250",
      "in": "br100",
      "out": ["br110"]
    }
  ]
}
```

Die erste Zeile prüft nur die Konfiguration. Die zweite richtet als root für maximal 180 Sekunden die Route ein. Bei der ersten Fehlermeldung anhalten.

```sh
/usr/bin/python3 -I -B haven_multicast.py routes.json --check-config &&
  /usr/bin/python3 -I -B -u haven_multicast.py routes.json --seconds 180
```

In einer zweiten Sitzung `ip -4 mroute show` aufrufen. Der passende Eintrag sollte `Iif: br100` und `Oifs: br110` enthalten. Erneut suchen, Paketweg und Rückantwort kontrollieren und auch unerwünschte Ports prüfen. Mit Strg+C beenden oder das Zeitlimit abwarten. Die Route muss anschließend verschwinden.

## 4. Dauerhaft installieren

Nur nach erfolgreichem Probelauf und in einem geeigneten Wartungsfenster als root ausführen.

```sh
sh install.sh install ./routes.json
sh install.sh status
systemctl is-enabled haven-multicast.service
journalctl -u haven-multicast.service -b -n 40 --no-pager
```

Programm und Konfiguration liegen danach unter `/data/haven-multicast`, die aktive Unit unter `/etc/systemd/system/haven-multicast.service`. Der Installer überschreibt weder fremde Dienste noch bestehende Datenverzeichnisse. Eine lokale Änderung der ursprünglichen `routes.json` im Download-Verzeichnis ändert die installierte Kopie nicht. [Konfiguration sicher austauschen](UNIFI.md#change-a-route).

**Bestehender Prototyp:** Eine funktionierende Installation kann unverändert bleiben. Die öffentliche Fassung erkennt die alte Verzeichnisstruktur als fremd. Bei einer Migration die bisherige Version sichern, mit ihrem eigenen Installer zurückbauen und das alte Datenverzeichnis sicher beiseitelegen. Erst dann frisch installieren.

## 5. Neustart, Update und Rückbau

Vor einem Update die bekannte Version, die lokale Konfiguration und die Prüfsummen außerhalb der Konsole sichern. Zusätzlich ein aktuelles Konsolen-Backup anlegen. Bei Bedarf den Dienst vor dem Update deinstallieren. Bis zur erneuten Aktivierung ist die Weiterleitung unterbrochen.

Nach dem Update Schnittstellen, Kernel, Python, Paketfilter, konkurrierende Dienste und Dateien erneut prüfen.

```sh
systemctl status haven-multicast.service --no-pager -l
journalctl -u haven-multicast.service -b -n 40 --no-pager
ip -4 mroute show
```

- **Unit vorhanden und aktiv.** Den Paketweg nochmals prüfen. Eine vorhandene Route allein belegt keine erfolgreiche Erkennung.
- **Nur die Unit fehlt.** Bei intakter, geprüfter öffentlicher Installation stellt `sh /data/haven-multicast/install.sh restore` die Unit wieder her, startet und aktiviert sie.
- **Programm oder Konfiguration fehlen.** Kompatibilität prüfen und mit dem gesicherten Release und der Sicherung der Konfiguration neu beginnen. Keine automatische Neuinstallation nach Updates.
- **Sofort anhalten.** `systemctl stop haven-multicast.service` beendet den aktuellen Dienst. Die Aktivierung beim nächsten Start bleibt unverändert.
- **Deinstallieren.** `sh /data/haven-multicast/install.sh uninstall` stoppt und deaktiviert den Dienst und entfernt die verwaltete Unit. Programm und Konfiguration bleiben als Sicherung erhalten. Danach `ip -4 mroute show` kontrollieren und überflüssige manuelle Firewall-Ausnahmen zurücknehmen.

Bei einem abweichenden Dienst oder veränderten Dateien zuerst die Ursache klären. Teile in öffentlichen Fehlermeldungen keine Rohmitschnitte, Gerätekennungen, Zugangsdaten oder privaten Netzpläne.

UniFi® ist eine Marke von Ubiquiti Inc. in den USA und weiteren Ländern. Alle genannten Marken gehören ihren jeweiligen Inhabern.
