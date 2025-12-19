#!/usr/bin/env python3
"""
D&D 5e Character Sheet Converter
Converteert standaard D&D character sheets naar beginner-friendly formaat
"""

import sys
import os
import re
import argparse
from pathlib import Path

try:
    import pdfplumber
except ImportError:
    pdfplumber = None

try:
    from PyPDF2 import PdfReader, PdfWriter
except ImportError:
    PdfReader = None
    PdfWriter = None

try:
    import pdfrw
except ImportError:
    pdfrw = None

try:
    from PyPDFForm import PdfWrapper
    PYPDFFORM_AVAILABLE = True
except ImportError:
    PYPDFFORM_AVAILABLE = False
    PdfWrapper = None

def extract_data_from_pdf(pdf_path):
    """Extraheer data uit PDF bestand - probeer eerst form data, anders tekst"""
    form_data = {}
    text = ""
    
    # Probeer eerst form data te extraheren (als het een form-based PDF is)
    if PYPDFFORM_AVAILABLE:
        try:
            pdf_wrapper = PdfWrapper(pdf_path)
            form_data = pdf_wrapper.data
            if form_data:
                print(f"Form data gevonden: {len(form_data)} velden")
                # Converteer form data naar tekst voor parsing van andere velden
                for key, value in form_data.items():
                    if value:
                        text += f"{key}: {value}\n"
        except Exception as e:
            print(f"Geen form data gevonden: {e}")
    
    # Als geen form data, probeer tekst extractie
    if not form_data:
        if pdfplumber:
            try:
                with pdfplumber.open(pdf_path) as pdf:
                    for page in pdf.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text += page_text + "\n"
            except Exception as e:
                print(f"Waarschuwing bij pdfplumber: {e}")
        
        # Fallback naar PyPDF2
        if not text and PdfReader:
            try:
                reader = PdfReader(pdf_path)
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
            except Exception as e:
                print(f"Waarschuwing bij PyPDF2: {e}")
    
    if not text.strip() and not form_data:
        raise ValueError("Kon geen data extraheren uit PDF.")
    
    return form_data, text

def find_field_value(form_data, field_pattern):
    """
    Zoek een field waarde in form_data door field namen te normaliseren (strip whitespace).
    Dit maakt de code robuuster tegen variaties in trailing/leading spaces.
    
    Args:
        form_data: Dictionary met form field namen en waarden
        field_pattern: De field naam om te zoeken (bijv. "Wpn3 AtkBonus")
    
    Returns:
        De waarde van het gevonden field, of None als niet gevonden
    """
    # Normaliseer het patroon (strip whitespace)
    normalized_pattern = field_pattern.strip()
    
    # Doorloop alle fields en vergelijk genormaliseerde namen
    for field_name, field_value in form_data.items():
        normalized_field = field_name.strip()
        if normalized_field == normalized_pattern:
            return field_value
    
    return None

def extract_skill_data(form_data, skill_name):
    """
    Extraheer skill waarde en proficiency tick uit form_data.
    
    Args:
        form_data: Dictionary met form field namen en waarden
        skill_name: Naam van de skill (bijv. 'Acrobatics', 'Animal Handling', 'Sleight of Hand')
    
    Returns:
        Tuple van (skill_value, skill_prof_value) of (None, None) als niet gevonden
    """
    # Normaliseer skill naam voor field matching
    skill_name_normalized = skill_name.replace(' ', '')
    skill_name_lower = skill_name.lower()
    
    # Speciale cases voor field namen die anders zijn
    special_cases = {
        'Animal Handling': ('Animal', 'AnimalHandlingProf'),
        'Sleight of Hand': ('SleightofHand', 'SleightOfHandProf'),
    }
    
    # Probeer verschillende varianten van field namen voor skill waarde
    skill_value = None
    if skill_name in special_cases:
        skill_value = find_field_value(form_data, special_cases[skill_name][0])
    if not skill_value:
        skill_value = find_field_value(form_data, skill_name)
    if not skill_value:
        skill_value = find_field_value(form_data, skill_name_normalized)
    
    # Probeer proficiency field
    skill_prof_value = None
    if skill_name in special_cases:
        skill_prof_value = find_field_value(form_data, special_cases[skill_name][1])
    if not skill_prof_value:
        skill_prof_value = find_field_value(form_data, f'{skill_name}Prof')
    if not skill_prof_value:
        skill_prof_value = find_field_value(form_data, f'{skill_name_normalized}Prof')
    
    if skill_value:
        skill_value = str(skill_value).strip()
    else:
        skill_value = None
    
    if skill_prof_value:
        skill_prof_value = str(skill_prof_value).strip()
        if not skill_prof_value:
            skill_prof_value = None
    else:
        skill_prof_value = None
    
    return (skill_value, skill_prof_value)

def fill_skill_data(filled_data, template_fields, character_data, skill_name):
    """
    Vul skill waarde en tick in de output PDF.
    
    Args:
        filled_data: Dictionary met data die ingevuld moet worden
        template_fields: Dictionary met beschikbare template fields
        character_data: Dictionary met geëxtraheerde character data
        skill_name: Naam van de skill (bijv. 'Acrobatics', 'Animal Handling')
    
    Returns:
        True als skill data is ingevuld, False anders
    """
    # Normaliseer skill naam voor field matching
    skill_name_normalized = skill_name.replace(' ', '')
    
    # Data keys gebruiken lowercase met underscores
    skill_key = skill_name.lower().replace(' ', '_')
    skill_prof_key = f'{skill_key}_prof'
    
    # Output field namen
    skill_score_field = f'{skill_name} Score'
    skill_tick_field = f'{skill_name} Tick'
    
    filled = False
    
    # Vul skill waarde in
    if character_data.get(skill_key):
        if skill_score_field in template_fields:
            filled_data[skill_score_field] = character_data[skill_key]
            print(f"  {skill_name} -> {skill_score_field} = {character_data[skill_key]}")
            filled = True
    
    # Vul skill tick in als proficiency is aangevinkt
    if character_data.get(skill_prof_key):
        prof_value = str(character_data[skill_prof_key]).strip()
        if prof_value:
            if skill_tick_field in template_fields:
                filled_data[skill_tick_field] = True
                print(f"  {skill_name} Tick -> {skill_tick_field} = True (proficiency: {prof_value})")
                filled = True
    
    return filled

def filter_standard_actions(actions_text):
    """
    Filter standaard acties uit actions tekst.
    Verwijdert het gedeelte met "=== ACTIONS ===" en de standaard acties lijst.
    
    Args:
        actions_text: De ruwe actions tekst
    
    Returns:
        Gefilterde actions tekst zonder standaard acties
    """
    if not actions_text:
        return actions_text
    
    # Zoek naar "=== ACTIONS ===" en verwijder alles tot aan de eerste echte actie
    # We zoeken naar het patroon en verwijderen alles vanaf "=== ACTIONS ===" 
    # tot aan het einde van de standaard acties lijst (herkenbaar aan "Influence" als laatste item)
    
    # Pattern: "=== ACTIONS ===" + "Standard Actions" + de standaard acties lijst + optionele whitespace
    # Gebruik een non-greedy match tot aan het einde van de standaard acties lijst
    # Match alles vanaf "=== ACTIONS ===" tot aan "Influence" gevolgd door whitespace/lege regels
    
    # Eerste poging: match het hele blok vanaf "=== ACTIONS ===" tot aan het einde van de standaard lijst
    pattern = r'=== ACTIONS ===.*?Standard Actions.*?Influence\s*\n*\s*\n*'
    
    filtered_text = re.sub(pattern, '', actions_text, flags=re.IGNORECASE | re.MULTILINE | re.DOTALL)
    
    # Als dat niet werkt, probeer een meer specifieke pattern
    if filtered_text == actions_text:
        # Probeer alleen de header en "Standard Actions" regel te verwijderen
        filtered_text = re.sub(r'=== ACTIONS ===\s*\n?\s*Standard Actions\s*\n?', '', actions_text, flags=re.IGNORECASE | re.MULTILINE)
        # Verwijder dan de standaard acties lijst
        standard_actions = r'Attack, Magic, Dash, Disengage, Dodge, Help, Hide, Ready, Search, Utilize, Opportunity Attack, Grapple, Shove, Improvise, Two-Weapon Fighting, Interact with an Object, Study, Influence'
        filtered_text = re.sub(standard_actions, '', filtered_text, flags=re.IGNORECASE)
    
    # Cleanup: verwijder lege regels aan het begin en normaliseer whitespace
    filtered_text = filtered_text.lstrip()
    # Verwijder meerdere opeenvolgende lege regels
    filtered_text = re.sub(r'\n{3,}', '\n\n', filtered_text)
    
    return filtered_text

def parse_character_data(form_data, text):
    """Parse character data uit form data en/of geëxtraheerde tekst"""
    data = {}
    
    # Eerst proberen form data te gebruiken (betrouwbaarder)
    if form_data:
        # Character naam
        name_fields = ['CharacterName', 'CHARACTER NAME', 'Character Name', 'Name']
        for field in name_fields:
            if field in form_data and form_data[field]:
                data['name'] = str(form_data[field]).strip()
                break
        
        # Class - zoek eerst naar "CLASS  LEVEL" of "spellCastingClass"
        # Prioriteit: spellCastingClass > CLASS  LEVEL
        class_found = False
        
        # Eerst spellCastingClass proberen
        for field, value in form_data.items():
            if 'spellcastingclass' in field.lower():
                class_val = str(value).strip()
                if class_val and len(class_val) <= 30:
                    data['class'] = class_val
                    class_found = True
                    break
        
        # Anders CLASS  LEVEL proberen
        if not class_found:
            for field, value in form_data.items():
                field_lower = field.lower()
                if 'class' in field_lower and 'level' in field_lower:
                    class_val = str(value).strip()
                    # Als "Class Level" format (bijv. "Cleric 4"), haal alleen class eruit
                    class_match = re.match(r'^([A-Za-z\s]+)\s*\d+', class_val)
                    if class_match:
                        class_val = class_match.group(1).strip()
                    elif '&' in class_val:
                        class_val = class_val.split('&')[0].strip()
                    if class_val and len(class_val) <= 30 and class_val.lower() != 'level':
                        data['class'] = class_val
                        break
        
        # Race
        race_fields = ['Race', 'RACE', 'Species']
        for field in race_fields:
            if field in form_data and form_data[field]:
                race_val = str(form_data[field]).strip()
                if race_val and len(race_val) <= 30:
                    data['race'] = race_val
                    break
        
        # Background
        background_fields = ['Background', 'BACKGROUND']
        for field in background_fields:
            if field in form_data and form_data[field]:
                background_val = str(form_data[field]).strip()
                if background_val:
                    data['background'] = background_val
                    break
        
        # Level - zoek in "CLASS  LEVEL" fields
        for field, value in form_data.items():
            field_lower = field.lower()
            if 'class' in field_lower and 'level' in field_lower:
                level_val = str(value).strip()
                # Zoek getal (bijv. "Cleric 4" -> "4")
                level_match = re.search(r'\b(\d+)\b', level_val)
                if level_match:
                    level_num = level_match.group(1)
                    # Zorg dat het niet 0 is (soms staat er "Class 0" voor lege velden)
                    if level_num != '0':
                        data['level'] = level_num
                        break
        
        # Ability scores uit form data
        ability_mapping = {
            'strength': ['STR', 'Strength', 'STRENGTH'],
            'dexterity': ['DEX', 'Dexterity', 'DEXTERITY'],
            'constitution': ['CON', 'Constitution', 'CONSTITUTION'],
            'intelligence': ['INT', 'Intelligence', 'INTELLIGENCE'],
            'wisdom': ['WIS', 'Wisdom', 'WISDOM'],
            'charisma': ['CHA', 'Charisma', 'CHARISMA'],
        }
        
        for key, field_names in ability_mapping.items():
            for field_name in field_names:
                # Zoek naar field namen die deze ability bevatten
                for form_field, value in form_data.items():
                    if field_name.lower() in form_field.lower() and 'score' in form_field.lower():
                        try:
                            score = int(value)
                            data[key] = score
                            data[f'{key}_mod'] = (score - 10) // 2
                            break
                        except (ValueError, TypeError):
                            pass
        
        # Saving Throw Proficiency Ticks - extraheer uit SAVING THROWS frame
        # De field namen zijn: StrProf, DexProf, ConProf, IntProf, WisProf, ChaProf
        # De waarde is "•" (bullet) als aangevinkt, of leeg als niet aangevinkt
        saving_throw_prof_mapping = {
            'strength': 'StrProf',
            'dexterity': 'DexProf',
            'constitution': 'ConProf',
            'intelligence': 'IntProf',
            'wisdom': 'WisProf',
            'charisma': 'ChaProf',
        }
        
        for key, field_name in saving_throw_prof_mapping.items():
            prof_tick = find_field_value(form_data, field_name)
            
            if prof_tick:
                prof_tick_str = str(prof_tick).strip()
                # Check of de waarde "•" (bullet character) is - dit betekent dat de tick is aangevinkt
                # De bullet character kan ook worden weergegeven als verschillende unicode karakters
                bullet_chars = ['•', '·', '●', '○', '▪', '▫', '\u2022', '\u25CF', '\u25E6']
                # Check of de string een bullet character bevat (kan ook whitespace hebben)
                is_checked = any(bullet in prof_tick_str for bullet in bullet_chars) or prof_tick_str in bullet_chars
                
                if is_checked:
                    data[f'{key}_save_prof'] = True
                    # Toon de exacte waarde voor debugging (escape speciale karakters)
                    value_repr = repr(prof_tick_str) if prof_tick_str else '(leeg)'
                    print(f"  {key} save proficiency tick gevonden: {field_name} = {value_repr} (aangevinkt)")
                else:
                    data[f'{key}_save_prof'] = False
                    value_repr = repr(prof_tick_str) if prof_tick_str else '(leeg)'
                    print(f"  {key} save proficiency tick niet aangevinkt: {field_name} = {value_repr}")
            else:
                data[f'{key}_save_prof'] = False
                print(f"  {key} save proficiency tick veld niet gevonden: {field_name}")
        
        # AC en HP
        for field, value in form_data.items():
            field_lower = field.lower()
            if 'ac' in field_lower or 'armor class' in field_lower:
                try:
                    data['ac'] = str(int(value))
                except (ValueError, TypeError):
                    pass
            if 'hp' in field_lower and 'max' in field_lower:
                try:
                    data['max_hp'] = str(int(value))
                except (ValueError, TypeError):
                    pass
            elif 'hp' in field_lower and 'current' not in field_lower:
                try:
                    data['hp'] = str(int(value))
                except (ValueError, TypeError):
                    pass
        
        # Passive Perception
        # Zoek naar "Passive1" (meestal Passive Perception) of andere passive perception fields
        passive_fields = ['Passive1', 'Passive Perception', 'PassivePerception', 'PP']
        for field_name in passive_fields:
            if field_name in form_data and form_data[field_name]:
                try:
                    data['passive_perception'] = str(int(form_data[field_name]))
                    break
                except (ValueError, TypeError):
                    pass
        
        # Proficiency Bonus
        prof_fields = ['ProfBonus', 'Proficiency Bonus', 'ProficiencyBonus', 'PB']
        for field_name in prof_fields:
            if field_name in form_data and form_data[field_name]:
                prof_value = str(form_data[field_name]).strip()
                # Verwijder + teken als het er is, maar behoud het voor weergave
                if prof_value.startswith('+'):
                    data['proficiency_bonus'] = prof_value
                else:
                    # Als het alleen een getal is, voeg + toe
                    try:
                        prof_num = int(prof_value)
                        data['proficiency_bonus'] = f"+{prof_num}" if prof_num >= 0 else str(prof_num)
                    except (ValueError, TypeError):
                        data['proficiency_bonus'] = prof_value
                break
        
        # Initiative
        init_fields = ['Init', 'Initiative', 'INIT']
        for field_name in init_fields:
            if field_name in form_data and form_data[field_name]:
                init_value = str(form_data[field_name]).strip()
                # Behoud + of - teken voor weergave
                if init_value.startswith('+') or init_value.startswith('-'):
                    data['initiative'] = init_value
                else:
                    # Als het alleen een getal is, voeg + toe als positief
                    try:
                        init_num = int(init_value)
                        data['initiative'] = f"+{init_num}" if init_num >= 0 else str(init_num)
                    except (ValueError, TypeError):
                        data['initiative'] = init_value
                break
        
        # Speed/Movement - parseer verschillende speed waarden
        speed_fields = ['Speed', 'Movement', 'MOVEMENT']
        for field_name in speed_fields:
            if field_name in form_data and form_data[field_name]:
                speed_value = str(form_data[field_name]).strip()
                # Parseer speed waarden (bijv. "30 ft. (Walking)" of "30 ft. (Walking), 20 ft. (Climbing)")
                # Zoek naar waarde-type paren: "30 ft. (Walking)" -> 30, "20 ft. (Climbing)" -> 20
                speed_values = []
                
                # Zoek naar patronen zoals "30 ft. (Walking)" of "30 (Walking)"
                # Pattern: getal gevolgd door optioneel "ft." en dan type tussen haakjes
                pattern = r'(\d+)\s*(?:ft\.?)?\s*\(([A-Za-z]+)\)'
                matches = re.findall(pattern, speed_value)
                
                if matches:
                    # Sorteer volgens voorkeursvolgorde van types
                    type_order = ['Walking', 'Climbing', 'Flying', 'Swimming', 'Burrowing']
                    sorted_matches = []
                    for preferred_type in type_order:
                        for value, speed_type in matches:
                            if speed_type.lower() == preferred_type.lower():
                                sorted_matches.append((value, speed_type))
                    # Voeg resterende matches toe
                    for value, speed_type in matches:
                        if (value, speed_type) not in sorted_matches:
                            sorted_matches.append((value, speed_type))
                    
                    # Extract alleen de waarden (getallen)
                    speed_values = [value for value, _ in sorted_matches]
                else:
                    # Als geen paren gevonden, zoek naar losse getallen
                    # Bijvoorbeeld: "30 ft." zonder type
                    number_match = re.search(r'(\d+)\s*(?:ft\.?)?', speed_value)
                    if number_match:
                        speed_values = [number_match.group(1)]
                
                # Format als 30/20/40 (alleen waarden, gescheiden door /)
                if speed_values:
                    data['movement'] = '/'.join(speed_values)
                else:
                    # Fallback: probeer eerste getal te vinden
                    fallback_match = re.search(r'(\d+)', speed_value)
                    if fallback_match:
                        data['movement'] = fallback_match.group(1)
                    else:
                        data['movement'] = speed_value
                break
        
        # Hit Dice - parseer "4d8" format
        hit_dice_fields = ['Total', 'Hit Dice', 'HitDice', 'HD']
        for field_name in hit_dice_fields:
            if field_name in form_data and form_data[field_name]:
                hit_dice_value = str(form_data[field_name]).strip()
                # Parseer format zoals "4d8" of "Total (4d8)"
                # Verwijder "Total (" prefix als aanwezig
                hit_dice_value = re.sub(r'^Total\s*\(?', '', hit_dice_value)
                hit_dice_value = re.sub(r'\)\s*$', '', hit_dice_value)
                
                # Zoek naar pattern: getal gevolgd door d gevolgd door getal
                hit_dice_match = re.match(r'(\d+)d(\d+)', hit_dice_value)
                if hit_dice_match:
                    hit_dice_count = hit_dice_match.group(1)  # "4"
                    hit_die_type = f"d{hit_dice_match.group(2)}"  # "d8"
                    data['hit_dice_total'] = hit_dice_count
                    data['hit_die'] = hit_die_type
                break
        
        # Weapon Attacks - extraheer alle weapons (geen limiet voor HTML)
        weapons = []
        for i in range(1, 7):  # Check Wpn 1-6
            name_field_pattern = 'Wpn Name' if i == 1 else f'Wpn Name {i}'
            
            # Check of weapon bestaat (heeft een naam) - gebruik robuuste field lookup
            weapon_name_value = find_field_value(form_data, name_field_pattern)
            weapon_name = str(weapon_name_value).strip() if weapon_name_value else None
            
            if weapon_name:
                # Haal HIT/ATK bonus op - gebruik robuuste field lookup
                atk_bonus_value = find_field_value(form_data, f'Wpn{i} AtkBonus')
                atk_bonus = str(atk_bonus_value).strip() if atk_bonus_value else ''
                
                # Haal DAMAGE/TYPE op - gebruik robuuste field lookup
                damage_value = find_field_value(form_data, f'Wpn{i} Damage')
                damage = str(damage_value).strip() if damage_value else ''
                
                weapons.append({
                    'name': weapon_name,
                    'atk_bonus': atk_bonus,
                    'damage': damage
                })
        
        if weapons:
            data['weapons'] = weapons
        
        # Proficiencies & Training - extraheer uit ProficienciesLang field
        proficiencies_value = find_field_value(form_data, 'ProficienciesLang')
        if proficiencies_value:
            # Strip en normaliseer whitespace (vervang meerdere newlines met enkele)
            proficiencies_text = str(proficiencies_value).strip()
            # Normaliseer newlines (zorg dat het consistent is)
            proficiencies_text = re.sub(r'\n{3,}', '\n\n', proficiencies_text)  # Max 2 newlines achter elkaar
            data['proficiencies'] = proficiencies_text
        
        # Actions - extraheer uit Actions1 (en mogelijk Actions2) field
        actions_parts = []
        actions1_value = find_field_value(form_data, 'Actions1')
        if actions1_value:
            actions_parts.append(str(actions1_value).strip())
        
        actions2_value = find_field_value(form_data, 'Actions2')
        if actions2_value:
            actions_parts.append(str(actions2_value).strip())
        
        if actions_parts:
            # Combineer beide parts als ze bestaan
            actions_text = '\n\n'.join(actions_parts)
            # Normaliseer newlines (vervang meerdere newlines met enkele)
            actions_text = re.sub(r'\n{3,}', '\n\n', actions_text)  # Max 2 newlines achter elkaar
            # Filter standaard acties eruit
            actions_text = filter_standard_actions(actions_text)
            data['actions'] = actions_text
        
        # Spellcasting - extraheer spellcasting ability, spell save DC, en spell attack bonus
        spellcasting_ability = find_field_value(form_data, 'SpellcastingAbility')
        if not spellcasting_ability:
            spellcasting_ability = find_field_value(form_data, 'Spellcasting Ability')
        if not spellcasting_ability:
            # Probeer andere varianten
            for field, value in form_data.items():
                field_lower = field.lower()
                if 'spellcasting' in field_lower and 'ability' in field_lower:
                    spellcasting_ability = value
                    break
        
        spell_save_dc = find_field_value(form_data, 'SpellSaveDC')
        if not spell_save_dc:
            spell_save_dc = find_field_value(form_data, 'Spell Save DC')
        if not spell_save_dc:
            # Probeer andere varianten
            for field, value in form_data.items():
                field_lower = field.lower()
                if 'spell' in field_lower and 'save' in field_lower and 'dc' in field_lower:
                    spell_save_dc = value
                    break
        
        spell_attack_bonus = find_field_value(form_data, 'SpellAttackBonus')
        if not spell_attack_bonus:
            spell_attack_bonus = find_field_value(form_data, 'Spell Attack Bonus')
        if not spell_attack_bonus:
            spell_attack_bonus = find_field_value(form_data, 'SpellAttack')
        if not spell_attack_bonus:
            spell_attack_bonus = find_field_value(form_data, 'Spell Attack')
        if not spell_attack_bonus:
            spell_attack_bonus = find_field_value(form_data, 'Spell Atk Bonus')
        if not spell_attack_bonus:
            spell_attack_bonus = find_field_value(form_data, 'SpellAtkBonus')
        if not spell_attack_bonus:
            # Probeer andere varianten - zoek naar velden met spell en attack/atk/bonus
            for field, value in form_data.items():
                field_lower = field.lower()
                # Match spell + (attack of atk) of spell + bonus (maar niet save)
                if 'spell' in field_lower:
                    if ('attack' in field_lower or 'atk' in field_lower) and 'save' not in field_lower:
                        spell_attack_bonus = value
                        break
                    elif 'bonus' in field_lower and 'save' not in field_lower and 'dc' not in field_lower:
                        spell_attack_bonus = value
                        break
        
        # Debug: toon alle spell-gerelateerde velden als spell_attack_bonus niet gevonden is
        if not spell_attack_bonus and (spellcasting_ability or spell_save_dc):
            spell_fields = [field for field in form_data.keys() if 'spell' in field.lower()]
            if spell_fields:
                print(f"  Debug: Gevonden spell-gerelateerde velden: {spell_fields[:10]}")  # Toon eerste 10
        
        # Sla alleen op als ten minste één veld is gevonden
        if spellcasting_ability or spell_save_dc or spell_attack_bonus:
            data['spellcasting_ability'] = str(spellcasting_ability).strip() if spellcasting_ability else ''
            data['spell_save_dc'] = str(spell_save_dc).strip() if spell_save_dc else ''
            data['spell_attack_bonus'] = str(spell_attack_bonus).strip() if spell_attack_bonus else ''
            if spell_attack_bonus:
                print(f"  Spell Attack Bonus gevonden: {spell_attack_bonus}")
            elif spellcasting_ability or spell_save_dc:
                print(f"  Waarschuwing: Spell Attack Bonus niet gevonden (ability={bool(spellcasting_ability)}, save_dc={bool(spell_save_dc)})")
        
        # Spell Slot Headers - extraheer spellSlotHeaderN velden (N = 1, 2, 3, etc., skip 0)
        spell_slots = {}
        for i in range(1, 10):  # Check spellSlotHeader1 t/m spellSlotHeader9
            slot_field_name = f'spellSlotHeader{i}'
            slot_value = find_field_value(form_data, slot_field_name)
            if slot_value:
                slot_value_str = str(slot_value).strip()
                if slot_value_str:  # Alleen opslaan als er een waarde is
                    spell_slots[i] = slot_value_str
                    print(f"  Spell slot level {i} gevonden: {slot_value_str}")

        if spell_slots:
            data['spell_slots'] = spell_slots
        
        # Spell Names - extraheer spellNameN velden (N = 1, 2, 3, etc.)
        spell_names = []
        # Check eerst spellName zonder nummer
        spell_value = find_field_value(form_data, 'spellName')
        if spell_value:
            spell_value_str = str(spell_value).strip()
            if spell_value_str:
                spell_names.append(spell_value_str)
                print(f"  Spell name (zonder nummer) gevonden: {spell_value_str}")
        
        # Check spellName1 t/m spellName99 (ruime limiet)
        for i in range(1, 100):
            spell_field_name = f'spellName{i}'
            spell_value = find_field_value(form_data, spell_field_name)
            if spell_value:
                spell_value_str = str(spell_value).strip()
                if spell_value_str:  # Alleen opslaan als er een waarde is
                    spell_names.append(spell_value_str)
                    print(f"  Spell name {i} gevonden: {spell_value_str}")

        if spell_names:
            data['spell_names'] = spell_names
        
        # Save Modifiers - extraheer uit SaveModifiers field (onderste veld na saving throw modifiers)
        save_modifiers_value = find_field_value(form_data, 'SaveModifiers')
        if save_modifiers_value:
            # Strip en normaliseer whitespace
            save_modifiers_text = str(save_modifiers_value).strip()
            # Normaliseer newlines (vervang meerdere newlines met enkele)
            save_modifiers_text = re.sub(r'\n{3,}', '\n\n', save_modifiers_text)  # Max 2 newlines achter elkaar
            data['save_modifiers'] = save_modifiers_text
        
        # Defenses - extraheer uit Defenses field
        defenses_value = find_field_value(form_data, 'Defenses')
        if defenses_value:
            # Strip en normaliseer whitespace
            defenses_text = str(defenses_value).strip()
            # Normaliseer newlines (vervang meerdere newlines met enkele)
            defenses_text = re.sub(r'\n{3,}', '\n\n', defenses_text)  # Max 2 newlines achter elkaar
            data['defenses'] = defenses_text
        
        # Senses - extraheer uit AdditionalSenses field (laatste veld van SENSES frame)
        additional_senses_value = find_field_value(form_data, 'AdditionalSenses')
        if additional_senses_value:
            # Strip en normaliseer whitespace
            additional_senses_text = str(additional_senses_value).strip()
            # Normaliseer newlines (vervang meerdere newlines met enkele)
            additional_senses_text = re.sub(r'\n{3,}', '\n\n', additional_senses_text)  # Max 2 newlines achter elkaar
            data['additional_senses'] = additional_senses_text
        
        # ========================================================================
        # SKILLS EXTRACTIE - Rij voor rij in volgorde
        # ========================================================================
        # Rij 1: Acrobatics
        skill_name = 'Acrobatics'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 2: Animal Handling
        skill_name = 'Animal Handling'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 3: Arcana
        skill_name = 'Arcana'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 4: Athletics
        skill_name = 'Athletics'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 5: Deception
        skill_name = 'Deception'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 6: History
        skill_name = 'History'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 7: Insight
        skill_name = 'Insight'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 8: Intimidation
        skill_name = 'Intimidation'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 9: Investigation
        skill_name = 'Investigation'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 10: Medicine
        skill_name = 'Medicine'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 11: Nature
        skill_name = 'Nature'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 12: Perception
        skill_name = 'Perception'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 13: Performance
        skill_name = 'Performance'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 14: Persuasion
        skill_name = 'Persuasion'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 15: Religion
        skill_name = 'Religion'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 16: Sleight of Hand
        skill_name = 'Sleight of Hand'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 17: Stealth
        skill_name = 'Stealth'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        
        # Rij 18: Survival
        skill_name = 'Survival'
        skill_value, skill_prof_value = extract_skill_data(form_data, skill_name)
        if skill_value:
            data[skill_name.lower().replace(' ', '_')] = skill_value
        if skill_prof_value:
            data[f"{skill_name.lower().replace(' ', '_')}_prof"] = skill_prof_value
        # ========================================================================
    
    # Fallback naar tekst parsing als form data niet beschikbaar
    if not data.get('name'):
        name_patterns = [
            r'Character Name[:\s]+([A-Za-z\s\']{1,30})',
            r'Name[:\s]+([A-Za-z\s\']{1,30})',
            r'CHARACTER NAME[:\s]+([A-Za-z\s\']{1,30})',
        ]
        for pattern in name_patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
            if match and match.group(1):
                name = match.group(1).strip()
                if len(name) <= 30 and not re.search(r'[A-Z]{5,}', name):
                    data['name'] = name
                    break
    
    if 'name' not in data:
        data['name'] = 'Character'
    
    # Ability scores
    abilities = {
        'strength': ['Strength', 'STR'],
        'dexterity': ['Dexterity', 'DEX'],
        'constitution': ['Constitution', 'CON'],
        'intelligence': ['Intelligence', 'INT'],
        'wisdom': ['Wisdom', 'WIS'],
        'charisma': ['Charisma', 'CHA'],
    }
    
    for key, patterns in abilities.items():
        for pattern_name in patterns:
            pattern = rf'{pattern_name}[:\s]+(\d+)'
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                score = int(match.group(1))
                data[key] = score
                # Bereken modifier
                data[f'{key}_mod'] = (score - 10) // 2
                break
    
    # Level - alleen als nog niet gevonden in form data
    if 'level' not in data:
        level_match = re.search(r'Level[:\s]+(\d+)', text, re.IGNORECASE)
        if level_match:
            level_val = level_match.group(1)
            if level_val != '0':  # Skip 0 values
                data['level'] = level_val
    
    # Class - alleen als nog niet gevonden in form data
    if 'class' not in data:
        class_match = re.search(r'Class[:\s]+([A-Za-z\s]{1,30})', text, re.IGNORECASE)
        if class_match:
            class_name = class_match.group(1).strip()
            # Stop bij nieuwe regel of andere velden
            class_name = re.split(r'[\n\r]', class_name)[0].strip()
            if len(class_name) <= 30 and class_name.lower() != 'level':
                data['class'] = class_name
    
    # Race - beperk lengte
    race_match = re.search(r'Race[:\s]+([A-Za-z\s]{1,30})', text, re.IGNORECASE)
    if race_match:
        race_name = race_match.group(1).strip()
        race_name = re.split(r'[\n\r]', race_name)[0].strip()
        if len(race_name) <= 30:
            data['race'] = race_name
    
    # Background - alleen als nog niet gevonden in form data
    if 'background' not in data:
        background_match = re.search(r'Background[:\s]+(.+?)(?:\n|$)', text, re.IGNORECASE)
        if background_match:
            background_val = background_match.group(1).strip()
            background_val = re.split(r'[\n\r]', background_val)[0].strip()
            if background_val:
                data['background'] = background_val
    
    # AC (Armor Class)
    ac_match = re.search(r'AC[:\s]+(\d+)', text, re.IGNORECASE)
    if ac_match:
        data['ac'] = ac_match.group(1)
    
    # Passive Perception uit tekst
    passive_match = re.search(r'Passive\s+Perception[:\s]+(\d+)', text, re.IGNORECASE)
    if passive_match:
        data['passive_perception'] = passive_match.group(1)
    # Ook proberen met "PP" of "Passive"
    if 'passive_perception' not in data:
        pp_match = re.search(r'PP[:\s]+(\d+)', text, re.IGNORECASE)
        if pp_match:
            data['passive_perception'] = pp_match.group(1)
    
    # Proficiency Bonus uit tekst
    prof_match = re.search(r'Proficiency\s+Bonus[:\s]+([+-]?\d+)', text, re.IGNORECASE)
    if prof_match:
        prof_value = prof_match.group(1)
        if prof_value.startswith('+') or prof_value.startswith('-'):
            data['proficiency_bonus'] = prof_value
        else:
            data['proficiency_bonus'] = f"+{prof_value}"
    # Ook proberen met "PB" of "Prof Bonus"
    if 'proficiency_bonus' not in data:
        pb_match = re.search(r'(?:PB|Prof\s+Bonus)[:\s]+([+-]?\d+)', text, re.IGNORECASE)
        if pb_match:
            prof_value = pb_match.group(1)
            if prof_value.startswith('+') or prof_value.startswith('-'):
                data['proficiency_bonus'] = prof_value
            else:
                data['proficiency_bonus'] = f"+{prof_value}"
    
    # Initiative uit tekst
    init_match = re.search(r'Initiative[:\s]+([+-]?\d+)', text, re.IGNORECASE)
    if init_match:
        init_value = init_match.group(1)
        if init_value.startswith('+') or init_value.startswith('-'):
            data['initiative'] = init_value
        else:
            data['initiative'] = f"+{init_value}"
    # Ook proberen met "Init"
    if 'initiative' not in data:
        init_short_match = re.search(r'Init[:\s]+([+-]?\d+)', text, re.IGNORECASE)
        if init_short_match:
            init_value = init_short_match.group(1)
            if init_value.startswith('+') or init_value.startswith('-'):
                data['initiative'] = init_value
            else:
                data['initiative'] = f"+{init_value}"
    
    # Speed/Movement uit tekst
    if 'movement' not in data:
        speed_match = re.search(r'Speed[:\s]+(.+?)(?:\n|$)', text, re.IGNORECASE)
        if speed_match:
            speed_value = speed_match.group(1).strip()
            # Parseer speed waarden
            speed_values = []
            
            # Zoek naar patronen zoals "30 ft. (Walking)" of "30 (Walking)"
            pattern = r'(\d+)\s*(?:ft\.?)?\s*\(([A-Za-z]+)\)'
            matches = re.findall(pattern, speed_value)
            
            if matches:
                # Sorteer volgens voorkeursvolgorde van types
                type_order = ['Walking', 'Climbing', 'Flying', 'Swimming', 'Burrowing']
                sorted_matches = []
                for preferred_type in type_order:
                    for value, speed_type in matches:
                        if speed_type.lower() == preferred_type.lower():
                            sorted_matches.append((value, speed_type))
                # Voeg resterende matches toe
                for value, speed_type in matches:
                    if (value, speed_type) not in sorted_matches:
                        sorted_matches.append((value, speed_type))
                
                # Extract alleen de waarden (getallen)
                speed_values = [value for value, _ in sorted_matches]
            else:
                # Als geen paren gevonden, zoek naar losse getallen
                number_match = re.search(r'(\d+)\s*(?:ft\.?)?', speed_value)
                if number_match:
                    speed_values = [number_match.group(1)]
            
            # Format als 30/20/40 (alleen waarden, gescheiden door /)
            if speed_values:
                data['movement'] = '/'.join(speed_values)
            else:
                # Fallback: probeer eerste getal te vinden
                fallback_match = re.search(r'(\d+)', speed_value)
                if fallback_match:
                    data['movement'] = fallback_match.group(1)
                else:
                    data['movement'] = speed_value
    
    # Hit Dice uit tekst
    if 'hit_dice_total' not in data or 'hit_die' not in data:
        # Zoek naar "Hit Dice" of "Total" met "4d8" format
        hit_dice_match = re.search(r'(?:Hit\s+Dice|Total)[:\s(]*(\d+)d(\d+)', text, re.IGNORECASE)
        if hit_dice_match:
            hit_dice_count = hit_dice_match.group(1)  # "4"
            hit_die_type = f"d{hit_dice_match.group(2)}"  # "d8"
            data['hit_dice_total'] = hit_dice_count
            data['hit_die'] = hit_die_type
    
    # HP
    hp_match = re.search(r'HP[:\s]+(\d+)', text, re.IGNORECASE)
    if hp_match:
        data['hp'] = hp_match.group(1)
    
    # Max HP
    max_hp_match = re.search(r'Max HP[:\s]+(\d+)', text, re.IGNORECASE)
    if max_hp_match:
        data['max_hp'] = max_hp_match.group(1)
    
    return data

def get_form_fields(template_path):
    """Haal form field namen op uit template"""
    try:
        template = pdfrw.PdfReader(template_path)
        fields = {}
        
        if '/AcroForm' in template.Root and '/Fields' in template.Root.AcroForm:
            for field in template.Root.AcroForm.Fields:
                field_name = field.get('/T')
                if field_name:
                    fields[field_name] = field
        
        return fields
    except Exception as e:
        print(f"Waarschuwing: Kon form fields niet lezen: {e}")
        return {}

def fill_pdf_form(template_path, output_path, character_data, defrol=False):
    """Vul PDF formulier in met character data"""
    
    # Map character data naar mogelijke field namen
    field_mapping = {
        'name': str(character_data.get('name', '')),
        'character name': str(character_data.get('name', '')),
        'level': str(character_data.get('level', '')),
        'class': str(character_data.get('class', '')),
        'race': str(character_data.get('race', '')),
        'background': str(character_data.get('background', '')),
        'ac': str(character_data.get('ac', '')),
        'hp': str(character_data.get('hp', '')),
        'max hp': str(character_data.get('max_hp', '')),
        'passive_perception': str(character_data.get('passive_perception', '')),
        'proficiency_bonus': str(character_data.get('proficiency_bonus', '')),
        'initiative': str(character_data.get('initiative', '')),
        'movement': str(character_data.get('movement', '')),
        'hit_dice_total': str(character_data.get('hit_dice_total', '')),
        'hit_die': str(character_data.get('hit_die', '')),
        'strength': str(character_data.get('strength', '')),
        'dexterity': str(character_data.get('dexterity', '')),
        'constitution': str(character_data.get('constitution', '')),
        'intelligence': str(character_data.get('intelligence', '')),
        'wisdom': str(character_data.get('wisdom', '')),
        'charisma': str(character_data.get('charisma', '')),
    }
    
    # Probeer eerst PyPDFForm (beste optie)
    if PYPDFFORM_AVAILABLE:
        try:
            template = PdfWrapper(template_path, need_appearances=True)
            template_fields = template.data  # Dictionary met alle field namen
            
            # Map character data naar template field namen
            # Eerst exacte matches, dan partial matches
            filled_data = {}
            used_fields = set()  # Voorkom dubbele mapping
            
            # Exacte field mappings
            exact_mappings = {
                'name': 'Character Name',
                'character name': 'Character Name',
                'level': 'Level',
                'class': 'Class',
                'race': 'Race',
                'background': 'Background',
                'ac': 'Front_AC',
                'hp': 'Front_Max HP',
                'max hp': 'Front_Max HP',
                'passive_perception': 'Passive Perception',
                'proficiency_bonus': 'Proficiency Bonus',
                'initiative': 'Front_Initiative',
                'movement': 'Front_Speed',
                'hit_dice_total': 'Front_Total Hit Dice',
                'hit_die': 'Front_Hit Die',
                # Weapons worden later apart behandeld
                # Ability scores - zoek naar "Str Bonus", "Dex Bonus", etc.
                'strength': None,  # Wordt later gemapped
                'dexterity': None,
                'constitution': None,
                'intelligence': None,
                'wisdom': None,
                'charisma': None,
            }
            
            # Ability score mappings
            ability_mappings = {
                'strength': 'Str',
                'dexterity': 'Dex',
                'constitution': 'Con',
                'intelligence': 'Int',
                'wisdom': 'Wis',
                'charisma': 'Cha',
            }
            
            # Probeer eerst exacte mappings
            for key, value in field_mapping.items():
                if value and value.strip() and key in exact_mappings:
                    field_name = exact_mappings[key]
                    if field_name in template_fields:
                        # Als defrol mode: converteer AC naar AC-10 als modifier
                        if key == 'ac' and defrol:
                            try:
                                ac_value = int(value)
                                ac_modifier = ac_value - 10
                                # Format als modifier (+ of -)
                                if ac_modifier >= 0:
                                    value = f"+{ac_modifier}"
                                else:
                                    value = str(ac_modifier)
                                print(f"  Mapping: {key} -> {field_name} = {value} (AC {ac_value} -> AC-10 = {ac_modifier})")
                            except (ValueError, TypeError):
                                print(f"  Mapping: {key} -> {field_name} = {value} (kon AC niet converteren)")
                        else:
                            print(f"  Mapping: {key} -> {field_name} = {value}")
                        filled_data[field_name] = value
                        used_fields.add(field_name)
                        continue
            
            # Ability scores invullen (Bonus en Save)
            for key, value in field_mapping.items():
                if key in ability_mappings and value and value.strip():
                    abbr = ability_mappings[key]
                    # Zoek naar "Str Bonus", "Str Save", etc.
                    bonus_field = f"{abbr} Bonus"
                    save_field = f"{abbr} Save"
                    
                    # Bereken modifier voor Bonus (altijd uit ability score)
                    modifier = None
                    try:
                        score = int(value)
                        modifier = (score - 10) // 2
                        mod_str = f"+{modifier}" if modifier >= 0 else str(modifier)
                    except (ValueError, TypeError):
                        mod_str = value
                    
                    if bonus_field in template_fields:
                        filled_data[bonus_field] = mod_str
                        used_fields.add(bonus_field)
                        print(f"  Mapping: {key} modifier -> {bonus_field} = {mod_str}")
                    
                    # Bereken Save waarde: Bonus + Proficiency Bonus (als tick aanwezig)
                    if save_field in template_fields:
                        # Start met de bonus waarde (modifier)
                        if modifier is not None:
                            save_modifier = modifier  # Dit is al een integer
                        else:
                            # Als modifier niet kon worden berekend, gebruik fallback
                            save_modifier = 0
                            print(f"  Waarschuwing: Kon modifier niet berekenen voor {key}, gebruik 0 als basis")
                        
                        # Check of er een proficiency tick is voor deze saving throw
                        has_prof_tick = character_data.get(f'{key}_save_prof', False)
                        print(f"  Debug {key} save: has_prof_tick = {has_prof_tick}, modifier = {save_modifier}")
                        
                        if has_prof_tick:
                            # Haal proficiency bonus op en tel op bij modifier
                            prof_bonus_str = character_data.get('proficiency_bonus', '')
                            print(f"  Debug {key} save: proficiency_bonus = '{prof_bonus_str}'")
                            if prof_bonus_str:
                                try:
                                    # Parse proficiency bonus (kan "+2" of "2" zijn)
                                    prof_bonus_clean = prof_bonus_str.replace('+', '').strip()
                                    prof_bonus = int(prof_bonus_clean)
                                    save_modifier = save_modifier + prof_bonus
                                    print(f"  {key} save: {save_modifier - prof_bonus} (bonus) + {prof_bonus} (proficiency) = {save_modifier}")
                                except (ValueError, TypeError):
                                    # Als parsing faalt, gebruik alleen modifier
                                    print(f"  Waarschuwing: Kon proficiency bonus niet parsen voor {key} save: {prof_bonus_str}")
                        
                        # Format als modifier string
                        save_mod_str = f"+{save_modifier}" if save_modifier >= 0 else str(save_modifier)
                        filled_data[save_field] = save_mod_str
                        used_fields.add(save_field)
                        if has_prof_tick:
                            print(f"  Mapping: {key} save -> {save_field} = {save_mod_str} (bonus + proficiency)")
                        else:
                            print(f"  Mapping: {key} save -> {save_field} = {save_mod_str} (alleen bonus)")
            
            # Dan partial matches voor overige velden
            for key, value in field_mapping.items():
                if value and value.strip() and key not in exact_mappings and key not in ability_mappings:
                    key_lower = key.lower()
                    best_match = None
                    best_score = 0
                    
                    for field_name in template_fields.keys():
                        if field_name in used_fields:
                            continue
                            
                        field_lower = field_name.lower()
                        # Bereken match score
                        if key_lower == field_lower:
                            best_match = field_name
                            best_score = 100
                            break
                        elif key_lower in field_lower:
                            # Prefereer kortere matches
                            score = len(key_lower) / len(field_lower) * 50
                            if score > best_score:
                                best_match = field_name
                                best_score = score
                    
                    if best_match and best_score > 20:
                        filled_data[best_match] = value
                        used_fields.add(best_match)
                        print(f"  Mapping: {key} -> {best_match} = {value}")
            
            # Voeg weapons toe aan filled_data
            if character_data.get('weapons'):
                weapons = character_data['weapons']
                for i, weapon in enumerate(weapons[:3], start=1):  # Maximaal 3 weapons
                    name_field = f'Front_Weapon Name {i}'
                    atk_field = f'Front_Weapon Atk Bonus {i}'
                    damage_field = f'Front_Weapon Damage {i}'
                    
                    if name_field in template_fields:
                        filled_data[name_field] = weapon.get('name', '')
                        print(f"  Weapon {i}: {weapon.get('name')} -> {name_field} = {weapon.get('name')}")
                    if atk_field in template_fields:
                        filled_data[atk_field] = weapon.get('atk_bonus', '')
                        print(f"    ATK Bonus: {weapon.get('atk_bonus')} -> {atk_field}")
                    if damage_field in template_fields:
                        filled_data[damage_field] = weapon.get('damage', '')
                        print(f"    Damage: {weapon.get('damage')} -> {damage_field}")
            
            # Voeg save modifiers en defenses toe aan filled_data (1e veld in "STUFF I CAN DO")
            save_modifiers_field = 'Stuff I Can Do 01'
            if save_modifiers_field in template_fields:
                parts = []
                
                # Voeg save modifiers toe met header (als eerste)
                if character_data.get('save_modifiers'):
                    parts.append(f"=== SAVING THROWS ===\n{character_data['save_modifiers']}")
                
                # Voeg spell names toe na SAVING THROWS (met lege regel ertussen)
                if character_data.get('spell_names'):
                    if parts:  # Als er al SAVING THROWS is, voeg lege regel toe
                        parts.append('')
                    spell_names_text = '\n'.join(character_data['spell_names'])
                    parts.append(f"=== SPELLS ===\n{spell_names_text}")
                    print(f"  Spell Names ({len(character_data['spell_names'])} spells) -> {save_modifiers_field}")
                
                # Voeg defenses toe met lege regel en header
                if character_data.get('defenses'):
                    if parts:  # Als er al andere parts zijn, voeg lege regel toe
                        parts.append('')
                    parts.append(f"=== DEFENSES ===\n{character_data['defenses']}")
                
                # Voeg senses toe met lege regel en header
                if character_data.get('additional_senses'):
                    if parts:  # Als er al andere parts zijn, voeg lege regel toe
                        parts.append('')
                    parts.append(f"=== SENSES ===\n{character_data['additional_senses']}")
                
                # Combineer alle parts
                if parts:
                    combined_text = '\n'.join(parts)
                    filled_data[save_modifiers_field] = combined_text
                    if character_data.get('save_modifiers'):
                        print(f"  Save Modifiers -> {save_modifiers_field}")
                    if character_data.get('defenses'):
                        print(f"  Defenses -> {save_modifiers_field}")
                    if character_data.get('additional_senses'):
                        print(f"  Additional Senses -> {save_modifiers_field}")
            
            # Voeg proficiencies toe aan filled_data (2e veld in "STUFF I CAN DO")
            if character_data.get('proficiencies'):
                proficiencies_field = 'Stuff I Can Do 02'
                if proficiencies_field in template_fields:
                    filled_data[proficiencies_field] = character_data['proficiencies']
                    print(f"  Proficiencies -> {proficiencies_field}")
            
            # Voeg spellcasting en actions toe aan filled_data (in "OTHER COMBAT STUFF")
            actions_field = 'Other Combat Stuff'
            if actions_field in template_fields:
                parts = []
                
                # Voeg spellcasting informatie toe als eerste (als aanwezig)
                if (character_data.get('spellcasting_ability') or 
                    character_data.get('spell_save_dc') or 
                    character_data.get('spell_attack_bonus')):
                    spellcasting_parts = []
                    spellcasting_parts.append('=== SPELCASTING ===')
                    
                    ability = str(character_data.get('spellcasting_ability', '')).strip()
                    save_dc = str(character_data.get('spell_save_dc', '')).strip()
                    attack_bonus = str(character_data.get('spell_attack_bonus', '')).strip()
                    
                    # Bouw spellcasting regel op met alleen velden die waarden hebben
                    spellcasting_line_parts = []
                    if ability:
                        spellcasting_line_parts.append(f"Ability: {ability}")
                    if save_dc:
                        spellcasting_line_parts.append(f"Save DC: {save_dc}")
                    if attack_bonus:
                        spellcasting_line_parts.append(f"ATK: {attack_bonus}")
                    
                    if spellcasting_line_parts:
                        spellcasting_line = ', '.join(spellcasting_line_parts)
                        spellcasting_parts.append(spellcasting_line)
                        
                        # Voeg spell slots toe (als aanwezig)
                        if character_data.get('spell_slots'):
                            spell_slots = character_data['spell_slots']
                            # Sorteer op level (key) en voeg toe
                            for level in sorted(spell_slots.keys()):
                                slot_value = spell_slots[level]
                                spellcasting_parts.append(f"Level {level}: {slot_value}")
                        
                        parts.append('\n'.join(spellcasting_parts))
                
                # Voeg actions toe (als aanwezig)
                if character_data.get('actions'):
                    if parts:  # Als er al spellcasting is, voeg lege regel toe
                        parts.append('')
                    parts.append(character_data['actions'])
                
                # Combineer alle parts
                if parts:
                    combined_text = '\n'.join(parts)
                    filled_data[actions_field] = combined_text
                    if character_data.get('spellcasting_ability') or character_data.get('spell_save_dc') or character_data.get('spell_attack_bonus'):
                        print(f"  Spellcasting -> {actions_field}")
                    if character_data.get('actions'):
                        print(f"  Actions -> {actions_field}")
            
            # ========================================================================
            # SKILLS INVULLING - Rij voor rij in volgorde (moet overeenkomen met extractie)
            # ========================================================================
            # Rij 1: Acrobatics
            skill_name = 'Acrobatics'
            fill_skill_data(filled_data, template_fields, character_data, skill_name)
            
            # Rij 2: Animal Handling
            skill_name = 'Animal Handling'
            fill_skill_data(filled_data, template_fields, character_data, skill_name)
            
            # Rij 3: Arcana
            skill_name = 'Arcana'
            fill_skill_data(filled_data, template_fields, character_data, skill_name)
            
            # Rij 4: Athletics
            skill_name = 'Athletics'
            fill_skill_data(filled_data, template_fields, character_data, skill_name)
            
            # Rij 5: Deception
            skill_name = 'Deception'
            fill_skill_data(filled_data, template_fields, character_data, skill_name)
            
            # Rij 6: History
            skill_name = 'History'
            fill_skill_data(filled_data, template_fields, character_data, skill_name)
            
            # Rij 7: Insight
            skill_name = 'Insight'
            fill_skill_data(filled_data, template_fields, character_data, skill_name)
            
            # Rij 8: Intimidation
            skill_name = 'Intimidation'
            fill_skill_data(filled_data, template_fields, character_data, skill_name)
            
            # Rij 9: Investigation
            skill_name = 'Investigation'
            fill_skill_data(filled_data, template_fields, character_data, skill_name)
            
            # Rij 10: Medicine
            skill_name = 'Medicine'
            fill_skill_data(filled_data, template_fields, character_data, skill_name)
            
            # Rij 11: Nature
            skill_name = 'Nature'
            fill_skill_data(filled_data, template_fields, character_data, skill_name)
            
            # Rij 12: Perception
            skill_name = 'Perception'
            fill_skill_data(filled_data, template_fields, character_data, skill_name)
            
            # Rij 13: Performance
            # Correctie: Performance output veld krijgt Persuasion input waarde (velden zijn verschoven)
            skill_name = 'Performance'
            skill_key = 'persuasion'
            skill_prof_key = 'persuasion_prof'
            skill_score_field = f'{skill_name} Score'
            skill_tick_field = f'{skill_name} Tick'
            if character_data.get(skill_key) and skill_score_field in template_fields:
                filled_data[skill_score_field] = character_data[skill_key]
            if character_data.get(skill_prof_key):
                prof_value = str(character_data[skill_prof_key]).strip()
                if prof_value and skill_tick_field in template_fields:
                    filled_data[skill_tick_field] = True
            
            # Rij 14: Persuasion
            # Correctie: Persuasion output veld krijgt Sleight of Hand input waarde (velden zijn verschoven)
            skill_name = 'Persuasion'
            skill_key = 'sleight_of_hand'
            skill_prof_key = 'sleight_of_hand_prof'
            skill_score_field = f'{skill_name} Score'
            skill_tick_field = f'{skill_name} Tick'
            if character_data.get(skill_key) and skill_score_field in template_fields:
                filled_data[skill_score_field] = character_data[skill_key]
            if character_data.get(skill_prof_key):
                prof_value = str(character_data[skill_prof_key]).strip()
                if prof_value and skill_tick_field in template_fields:
                    filled_data[skill_tick_field] = True
            
            # Rij 15: Religion
            # Correctie: Religion output veld krijgt Performance input waarde (velden zijn verschoven)
            skill_name = 'Religion'
            skill_key = 'performance'
            skill_prof_key = 'performance_prof'
            skill_score_field = f'{skill_name} Score'
            skill_tick_field = f'{skill_name} Tick'
            if character_data.get(skill_key) and skill_score_field in template_fields:
                filled_data[skill_score_field] = character_data[skill_key]
            if character_data.get(skill_prof_key):
                prof_value = str(character_data[skill_prof_key]).strip()
                if prof_value and skill_tick_field in template_fields:
                    filled_data[skill_tick_field] = True
            
            # Rij 16: Sleight of Hand
            # Correctie: Sleight of Hand output veld krijgt Religion input waarde (velden zijn verschoven)
            skill_name = 'Sleight of Hand'
            skill_key = 'religion'
            skill_prof_key = 'religion_prof'
            skill_score_field = f'{skill_name} Score'
            skill_tick_field = f'{skill_name} Tick'
            if character_data.get(skill_key) and skill_score_field in template_fields:
                filled_data[skill_score_field] = character_data[skill_key]
            if character_data.get(skill_prof_key):
                prof_value = str(character_data[skill_prof_key]).strip()
                if prof_value and skill_tick_field in template_fields:
                    filled_data[skill_tick_field] = True
            
            # Rij 17: Stealth
            skill_name = 'Stealth'
            fill_skill_data(filled_data, template_fields, character_data, skill_name)
            
            # Rij 18: Survival
            skill_name = 'Survival'
            fill_skill_data(filled_data, template_fields, character_data, skill_name)
            # ========================================================================
            
            # Vul template in met gevonden fields - gebruik fill() methode
            if filled_data:
                filled_pdf = template.fill(filled_data)
                
                # Probeer bestaand bestand te verwijderen als het bestaat (kan locked zijn)
                if output_path.exists():
                    try:
                        output_path.unlink()
                    except PermissionError:
                        # Bestand is locked, probeer na korte wachttijd opnieuw
                        import time
                        time.sleep(0.5)
                        try:
                            output_path.unlink()
                        except PermissionError:
                            pass  # Laat het schrijven proberen, geeft betere error
                
                filled_pdf.write(str(output_path))
                print(f"  {len(filled_data)} velden ingevuld")
                return True
            else:
                print("  Geen matching form fields gevonden in template")
                print(f"  Beschikbare fields: {list(template_fields.keys())[:10]}...")
        except PermissionError as pe:
            print(f"Fout: Kan niet schrijven naar {output_path}")
            print(f"  Het bestand is waarschijnlijk open in een PDF viewer of andere applicatie.")
            print(f"  Sluit het bestand en probeer opnieuw.")
            raise
        except Exception as e:
            print(f"Waarschuwing bij PyPDFForm: {e}")
            import traceback
            traceback.print_exc()
    
    # Fallback naar pdfrw
    if pdfrw:
        try:
            template = pdfrw.PdfReader(template_path)
            
            # Vul form fields in
            if '/AcroForm' in template.Root and '/Fields' in template.Root.AcroForm:
                for field in template.Root.AcroForm.Fields:
                    field_name = field.get('/T')
                    if field_name:
                        field_name_lower = str(field_name).lower()
                        
                        # Zoek matching data
                        for key, value in field_mapping.items():
                            if key in field_name_lower and value:
                                field.update(pdfrw.PdfDict(V=value, Ff=1))
                                break
            
            # Probeer bestaand bestand te verwijderen als het bestaat
            if Path(output_path).exists():
                try:
                    Path(output_path).unlink()
                except PermissionError:
                    import time
                    time.sleep(0.5)
                    try:
                        Path(output_path).unlink()
                    except PermissionError:
                        pass
            
            # Sla op
            pdfrw.PdfWriter().write(output_path, template)
            return True
        except PermissionError as pe:
            print(f"Fout: Kan niet schrijven naar {output_path}")
            print(f"  Het bestand is waarschijnlijk open in een PDF viewer of andere applicatie.")
            print(f"  Sluit het bestand en probeer opnieuw.")
            raise
        except Exception as e:
            print(f"Waarschuwing bij pdfrw: {e}")
    
    # Laatste fallback: PyPDF2 (beperkte form support)
    if PdfReader and PdfWriter:
        try:
            reader = PdfReader(template_path)
            writer = PdfWriter()
            
            # Kopieer alle pages
            for page in reader.pages:
                writer.add_page(page)
            
            # Probeer form fields in te vullen
            try:
                writer.update_page_form_field_values(writer.pages[0], field_mapping)
            except:
                pass  # PyPDF2 heeft beperkte form support
            
            # Probeer bestaand bestand te verwijderen als het bestaat
            if Path(output_path).exists():
                try:
                    Path(output_path).unlink()
                except PermissionError:
                    import time
                    time.sleep(0.5)
                    try:
                        Path(output_path).unlink()
                    except PermissionError:
                        pass
            
            with open(output_path, 'wb') as output_file:
                writer.write(output_file)
            
            return True
        except PermissionError as pe:
            print(f"Fout: Kan niet schrijven naar {output_path}")
            print(f"  Het bestand is waarschijnlijk open in een PDF viewer of andere applicatie.")
            print(f"  Sluit het bestand en probeer opnieuw.")
            raise
        except Exception as e:
            print(f"Waarschuwing bij PyPDF2: {e}")
    
    raise RuntimeError("Geen werkende PDF library gevonden. Installeer pdfrw of PyPDFForm.")

def convert_character_sheet(input_path, template_path, output_dir, defrol=False):
    """Hoofdfunctie voor conversie"""
    print(f"Laden van input PDF: {input_path}")
    
    # Extraheer data
    print("Data extraheren uit PDF...")
    form_data, text = extract_data_from_pdf(input_path)
    
    if not text.strip() and not form_data:
        print("Waarschuwing: Geen data gevonden in PDF. Mogelijk gescande afbeelding.")
        print("OCR is nodig voor dit bestand.")
        return False
    
    # Parse character data
    print("Character data parsen...")
    character_data = parse_character_data(form_data, text)
    
    print(f"\nGevonden character data:")
    for key, value in character_data.items():
        print(f"  {key}: {value}")
    
    # Bepaal output bestandsnaam - sanitize voor bestandssysteem
    character_name = character_data.get('name', 'Character')
    # Verwijder ongeldige karakters voor bestandsnamen
    character_name = re.sub(r'[<>:"/\\|?*\n\r\t]', '', character_name)
    character_name = character_name.replace(' ', '_')
    # Beperk lengte
    if len(character_name) > 100:
        character_name = character_name[:100]
    if not character_name or character_name.strip() == '':
        character_name = 'Character'
    
    # Genereer altijd 2 PDFs: normale versie en defrol versie
    output_path_normal = Path(output_dir) / f"{character_name}.pdf"
    output_path_defrol = Path(output_dir) / f"{character_name}-def.pdf"
    
    success_normal = False
    success_defrol = False
    
    # Vul template in - normale versie
    print(f"\nTemplate invullen (normale versie)...")
    success_normal = fill_pdf_form(template_path, output_path_normal, character_data, defrol=False)
    
    if success_normal:
        print(f"  Normale versie: {output_path_normal}")
    
    # Vul template in - defrol versie
    print(f"\nTemplate invullen (defrol versie)...")
    print("  Defrol mode: AC wordt geconverteerd naar AC-10 modifier")
    success_defrol = fill_pdf_form(template_path, output_path_defrol, character_data, defrol=True)
    
    if success_defrol:
        print(f"  Defrol versie: {output_path_defrol}")
    
    if success_normal and success_defrol:
        print(f"\nSuccesvol geconverteerd!")
        print(f"  Output (normaal): {output_path_normal}")
        print(f"  Output (defrol): {output_path_defrol}")
        return True
    else:
        if not success_normal:
            print("\nFout bij invullen template (normale versie)")
        if not success_defrol:
            print("\nFout bij invullen template (defrol versie)")
        return False

def main():
    """Main functie"""
    parser = argparse.ArgumentParser(description='Converteer D&D 5e character sheet naar beginner-friendly formaat')
    parser.add_argument('input_file', help='Input PDF bestand')
    parser.add_argument('--defrol', action='store_true', 
                       help='Converteer AC naar AC-10 modifier en voeg -def suffix toe aan output bestandsnaam')
    
    args = parser.parse_args()
    input_file = args.input_file
    defrol = args.defrol
    
    # Controleer of bestand bestaat
    if not os.path.exists(input_file):
        print(f"Fout: Input bestand niet gevonden: {input_file}")
        sys.exit(1)
    
    # Template en output paths
    template_path = "template/Beginner_Friendly_Character_Sheet_A4_BW_Form_Fillable.pdf"
    output_dir = "output"
    
    # Maak output directory aan
    os.makedirs(output_dir, exist_ok=True)
    
    # Controleer template
    if not os.path.exists(template_path):
        print(f"Fout: Template niet gevonden: {template_path}")
        sys.exit(1)
    
    # Voer conversie uit
    success = convert_character_sheet(input_file, template_path, output_dir, defrol=defrol)
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()

