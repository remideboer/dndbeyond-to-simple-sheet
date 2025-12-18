#!/usr/bin/env python3
"""
PDF Form Fields Extractor
Extraheert alle invulbare veldnamen uit een form-fillable PDF en schrijft ze naar een tekstbestand.
"""

import sys
import argparse
from pathlib import Path

try:
    from PyPDFForm import PdfWrapper
    PYPDFFORM_AVAILABLE = True
except ImportError:
    PYPDFFORM_AVAILABLE = False
    PdfWrapper = None

def extract_all_field_names(pdf_path, output_file=None):
    """
    Extraheer alle invulbare veldnamen uit PDF en schrijf naar tekstbestand.
    
    Args:
        pdf_path: Pad naar input PDF
        output_file: Pad naar output tekstbestand (optioneel, default: input_naam.txt)
    
    Returns:
        Dictionary met alle field namen en waarden
    """
    form_data = {}
    
    # Bepaal output bestandsnaam
    if not output_file:
        input_path = Path(pdf_path)
        output_file = input_path.parent / f"{input_path.stem}.txt"
    
    # Probeer form data te extraheren
    if PYPDFFORM_AVAILABLE:
        try:
            pdf_wrapper = PdfWrapper(pdf_path)
            form_data = pdf_wrapper.data
        except Exception as e:
            print(f"Waarschuwing: Kon form data niet extraheren: {e}")
            return {}
    else:
        print("Fout: PyPDFForm is niet geïnstalleerd. Installeer met: pip install PyPDFForm")
        return {}
    
    # Schrijf alle field namen naar bestand
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(f"Alle invulbare veldnamen uit: {pdf_path}\n")
            f.write(f"Aantal velden: {len(form_data)}\n")
            f.write("=" * 80 + "\n\n")
            
            if form_data:
                # Sorteer velden alfabetisch voor betere leesbaarheid
                sorted_fields = sorted(form_data.items(), key=lambda x: x[0].lower())
                
                for field_name, field_value in sorted_fields:
                    value_str = str(field_value).strip() if field_value else "(leeg)"
                    # Beperk lengte van waarde voor leesbaarheid
                    if len(value_str) > 100:
                        value_str = value_str[:100] + "..."
                    f.write(f"{field_name}\n")
                    f.write(f"  Waarde: {value_str}\n")
                    f.write("\n")
            else:
                f.write("Geen form fields gevonden in PDF.\n")
        
        print(f"Alle field namen opgeslagen naar: {output_file}")
        print(f"Totaal aantal velden: {len(form_data)}")
        return form_data
    except Exception as e:
        print(f"Fout bij schrijven field namen naar bestand: {e}")
        return form_data

def main():
    """Main functie"""
    parser = argparse.ArgumentParser(
        description='Extraheer alle invulbare veldnamen uit een form-fillable PDF en schrijf ze naar een tekstbestand.'
    )
    parser.add_argument('input_file', help='Input PDF bestand')
    parser.add_argument('-o', '--output', help='Output tekstbestand (optioneel, default: input_naam.txt)')
    
    args = parser.parse_args()
    input_file = args.input_file
    output_file = args.output
    
    # Controleer of bestand bestaat
    if not Path(input_file).exists():
        print(f"Fout: Input bestand niet gevonden: {input_file}")
        sys.exit(1)
    
    # Extraheer field namen
    form_data = extract_all_field_names(input_file, output_file)
    
    if not form_data:
        print("Waarschuwing: Geen form fields gevonden in PDF.")
        sys.exit(1)
    
    sys.exit(0)

if __name__ == "__main__":
    main()
