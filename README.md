# D&D Character Sheet Converter

Converteert standaard D&D 5e character sheets naar een beginner-friendly formaat.

## Installatie

### Python (Aanbevolen)

```bash
pip install -r requirements.txt
```

### JavaScript (Browser)

Geen installatie nodig. Open `index.html` in een moderne browser.

**Let op:** Voor de JavaScript versie heb je een lokale webserver nodig omdat browsers geen lokale bestanden direct kunnen laden. Gebruik bijvoorbeeld:

```bash
# Python
python -m http.server 8000

# Node.js
npx http-server

# Dan open: http://localhost:8000
```

## Gebruik

### Python Script

```bash
# Met specifiek bestand
python convert_character_sheet.py input/Mirrik.pdf

# Of zonder argument (gebruikt standaard input/Mirrik.pdf)
python convert_character_sheet.py
```

Het geconverteerde bestand wordt opgeslagen in de `output/` map met de naam van het character.

### JavaScript (Browser)

1. Start een lokale webserver in de project directory
2. Open `index.html` in je browser
3. Selecteer of sleep een PDF bestand
4. Klik op "Converteren"
5. Het bestand wordt automatisch gedownload

## Ondersteunde Velden

De converter probeert automatisch de volgende informatie te extraheren:

- Character naam
- Level
- Class
- Race
- Ability Scores (STR, DEX, CON, INT, WIS, CHA)
- AC (Armor Class)
- HP (Hit Points)

## Opmerkingen

- De converter werkt het beste met PDFs die tekst bevatten (niet alleen gescande afbeeldingen)
- Als een veld niet gevonden wordt, wordt het leeg gelaten
- Form field namen in het template moeten overeenkomen met de verwachte velden

## Troubleshooting

**"Template PDF niet gevonden" (JavaScript)**
- Zorg dat je een lokale webserver gebruikt, niet alleen `file://`

**"Geen tekst gevonden in PDF" (Python)**
- De PDF bevat mogelijk alleen gescande afbeeldingen. OCR is nodig voor dit type bestanden.

**Velden worden niet ingevuld**
- Controleer of de form field namen in het template overeenkomen met wat de converter verwacht
- Bekijk de console output om te zien welke data is gevonden

