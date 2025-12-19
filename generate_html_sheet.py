#!/usr/bin/env python3
"""
D&D 5e Character Sheet HTML Generator
Genereert een HTML pagina met dezelfde vormgeving als het output PDF template.
"""

import sys
import re
import argparse
from pathlib import Path

# Import extractie functies uit hoofdscript
from convert_character_sheet import extract_data_from_pdf, parse_character_data

def generate_html(character_data, output_path):
    """
    Genereer HTML pagina met character data.
    
    Args:
        character_data: Dictionary met character data
        output_path: Pad naar output HTML bestand
    """
    
    # Helper functie om waarde veilig te krijgen
    def get_value(key, default=''):
        value = character_data.get(key, default)
        return str(value) if value else default
    
    # Helper functie om checkbox checked te maken
    def is_checked(key):
        value = character_data.get(key)
        if value:
            value_str = str(value).strip()
            # Check voor bullet characters of andere "checked" indicatoren
            bullet_chars = ['•', '·', '●', '○', '▪', '▫']
            if any(bullet in value_str for bullet in bullet_chars) or value_str.lower() in ['true', 'yes', '1', 'on']:
                return 'checked'
        return ''
    
    # Skills lijst in dezelfde volgorde als in het script
    skills = [
        'Acrobatics', 'Animal Handling', 'Arcana', 'Athletics', 'Deception', 'History',
        'Insight', 'Intimidation', 'Investigation', 'Medicine', 'Nature', 'Perception',
        'Performance', 'Persuasion', 'Religion', 'Sleight of Hand', 'Stealth', 'Survival'
    ]
    
    # Ability mappings
    abilities = {
        'strength': {'name': 'STRENGTH', 'abbr': 'Str'},
        'dexterity': {'name': 'DEXTERITY', 'abbr': 'Dex'},
        'constitution': {'name': 'CONSTITUTION', 'abbr': 'Con'},
        'intelligence': {'name': 'INTELLIGENCE', 'abbr': 'Int'},
        'wisdom': {'name': 'WISDOM', 'abbr': 'Wis'},
        'charisma': {'name': 'CHARISMA', 'abbr': 'Cha'},
    }
    
    # Bereken ability modifiers
    ability_modifiers = {}
    for key, info in abilities.items():
        score = character_data.get(key)
        if score:
            try:
                score_int = int(score)
                modifier = (score_int - 10) // 2
                ability_modifiers[key] = f"+{modifier}" if modifier >= 0 else str(modifier)
            except (ValueError, TypeError):
                ability_modifiers[key] = get_value(f'{key}_mod', '')
        else:
            ability_modifiers[key] = get_value(f'{key}_mod', '')
    
    # Weapons - gebruik alle weapons uit input, geen limiet
    weapons = character_data.get('weapons', [])
    # Als er geen weapons zijn, voeg minstens 1 lege rij toe voor gebruikersinvoer
    if not weapons:
        weapons.append({'name': '', 'atk_bonus': '', 'damage': ''})
    
    # Spell slots
    spell_slots = character_data.get('spell_slots', {})
    spell_slots_text = ''
    if spell_slots:
        spell_slots_lines = []
        for level in sorted(spell_slots.keys()):
            spell_slots_lines.append(f"Level {level}: {spell_slots[level]}")
        spell_slots_text = '\n'.join(spell_slots_lines)
    
    # Build spellcasting text
    spellcasting_text = ''
    if (character_data.get('spellcasting_ability') or 
        character_data.get('spell_save_dc') or 
        character_data.get('spell_attack_bonus')):
        spellcasting_parts = ['=== SPELCASTING ===']
        spellcasting_line_parts = []
        if character_data.get('spellcasting_ability'):
            spellcasting_line_parts.append(f"Ability: {character_data['spellcasting_ability']}")
        if character_data.get('spell_save_dc'):
            spellcasting_line_parts.append(f"Save DC: {character_data['spell_save_dc']}")
        if character_data.get('spell_attack_bonus'):
            spellcasting_line_parts.append(f"ATK: {character_data['spell_attack_bonus']}")
        if spellcasting_line_parts:
            spellcasting_parts.append(', '.join(spellcasting_line_parts))
        if spell_slots_text:
            spellcasting_parts.append(spell_slots_text)
        spellcasting_text = '\n'.join(spellcasting_parts)
    
    # Other Combat Stuff
    other_combat_stuff = spellcasting_text
    if character_data.get('actions'):
        if other_combat_stuff:
            other_combat_stuff += '\n\n' + character_data['actions']
        else:
            other_combat_stuff = character_data['actions']
    
    # Stuff I Can Do 01 (Save Modifiers, Spell Names, Defenses, Senses)
    stuff_01_parts = []
    # Voeg save modifiers toe met header (als eerste)
    if character_data.get('save_modifiers'):
        stuff_01_parts.append(f"=== SAVING THROWS ===\n{character_data['save_modifiers']}")
    # Voeg spell names toe na SAVING THROWS (met lege regel ertussen)
    if character_data.get('spell_names'):
        if stuff_01_parts:  # Als er al SAVING THROWS is, voeg lege regel toe
            stuff_01_parts.append('')
        spell_names_text = '\n'.join(character_data['spell_names'])
        stuff_01_parts.append(f"=== SPELLS ===\n{spell_names_text}")
    if character_data.get('defenses'):
        if stuff_01_parts:  # Als er al andere parts zijn, voeg lege regel toe
            stuff_01_parts.append('')
        stuff_01_parts.append(f"=== DEFENSES ===\n{character_data['defenses']}")
    if character_data.get('additional_senses'):
        if stuff_01_parts:  # Als er al andere parts zijn, voeg lege regel toe
            stuff_01_parts.append('')
        stuff_01_parts.append(f"=== SENSES ===\n{character_data['additional_senses']}")
    stuff_01 = '\n'.join(stuff_01_parts)
    
    # Stuff I Can Do 02 (Proficiencies)
    stuff_02 = character_data.get('proficiencies', '')
    
    html_content = f"""<!DOCTYPE html>
<html lang="nl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>D&D 5e Character Sheet - {get_value('name', 'Character')}</title>
    <style>
        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }}
        
        @page {{
            size: A4 landscape;
            margin: 10mm;
        }}
        
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background-color: #f5f5f5;
            padding: 20px;
            color: #333;
        }}
        
        .character-sheet {{
            max-width: 1400px;
            width: 100%;
            margin: 0 auto;
            background: white;
            padding: 30px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            border-radius: 8px;
        }}
        
        .header-section {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
            padding-bottom: 15px;
            border-bottom: 2px solid #4a90e2;
        }}
        
        .character-name {{
            font-size: 32px;
            font-weight: bold;
            color: #2c3e50;
        }}
        
        .basic-info {{
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
            font-size: 14px;
        }}
        
        .info-field {{
            display: flex;
            flex-direction: column;
            gap: 5px;
        }}
        
        .info-label {{
            font-size: 11px;
            color: #7f8c8d;
            text-transform: uppercase;
            font-weight: 600;
        }}
        
        .info-input {{
            border: 1px solid #ddd;
            padding: 5px 8px;
            border-radius: 4px;
            font-size: 13px;
        }}
        
        .main-layout {{
            display: grid;
            grid-template-columns: 1fr 1fr 1fr;
            gap: 20px;
            margin-top: 20px;
        }}
        
        .left-column {{
            display: flex;
            flex-direction: column;
            gap: 15px;
        }}
        
        .center-column {{
            display: flex;
            flex-direction: column;
            gap: 15px;
        }}
        
        .right-column {{
            display: flex;
            flex-direction: column;
            gap: 15px;
        }}
        
        .section {{
            border: 1px solid #e0e0e0;
            border-radius: 6px;
            padding: 15px;
            background: #fafafa;
        }}
        
        .section-title {{
            font-size: 14px;
            font-weight: bold;
            color: #4a90e2;
            text-transform: uppercase;
            margin-bottom: 10px;
            padding-bottom: 5px;
            border-bottom: 1px solid #e0e0e0;
        }}
        
        .ability-scores {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 10px;
        }}
        
        .ability-box {{
            border: 2px solid #4a90e2;
            border-radius: 8px;
            padding: 12px;
            text-align: center;
            background: white;
        }}
        
        .ability-name {{
            font-size: 12px;
            font-weight: bold;
            color: #4a90e2;
            text-transform: uppercase;
            margin-bottom: 8px;
        }}
        
        .ability-bonus {{
            font-size: 24px;
            font-weight: bold;
            color: #2c3e50;
            margin: 5px 0;
        }}
        
        .ability-save {{
            font-size: 14px;
            color: #7f8c8d;
            margin-top: 5px;
        }}
        
        .ability-input {{
            width: 100%;
            border: none;
            border-bottom: 1px solid #ddd;
            padding: 3px;
            text-align: center;
            font-size: 20px;
            background: transparent;
        }}
        
        .ability-save-input {{
            width: 60px;
            border: none;
            border-bottom: 1px solid #ddd;
            padding: 2px;
            text-align: center;
            font-size: 14px;
            background: transparent;
        }}
        
        .skills-list {{
            display: flex;
            flex-direction: column;
            gap: 8px;
        }}
        
        .skill-row {{
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 5px;
            border-radius: 4px;
        }}
        
        .skill-row:hover {{
            background: #f0f0f0;
        }}
        
        .skill-checkbox {{
            width: 18px;
            height: 18px;
            cursor: pointer;
        }}
        
        .skill-modifier {{
            font-weight: bold;
            min-width: 50px;
            text-align: right;
        }}
        
        .skill-name {{
            flex: 1;
            font-size: 13px;
        }}
        
        .skill-input {{
            width: 60px;
            border: 1px solid #ddd;
            padding: 3px 5px;
            border-radius: 3px;
            font-size: 12px;
        }}
        
        .combat-stats {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 10px;
            margin-bottom: 15px;
        }}
        
        .combat-stat-box {{
            border: 1px solid #ddd;
            border-radius: 6px;
            padding: 10px;
            text-align: center;
            background: white;
        }}
        
        .combat-stat-label {{
            font-size: 11px;
            color: #7f8c8d;
            text-transform: uppercase;
            margin-bottom: 5px;
        }}
        
        .combat-stat-value {{
            font-size: 18px;
            font-weight: bold;
            color: #2c3e50;
        }}
        
        .combat-stat-input {{
            width: 100%;
            border: none;
            border-bottom: 1px solid #ddd;
            padding: 5px;
            text-align: center;
            font-size: 16px;
            background: transparent;
        }}
        
        .hp-section {{
            display: grid;
            grid-template-columns: 2fr 1fr;
            gap: 10px;
            margin-bottom: 15px;
        }}
        
        .hp-box {{
            border: 1px solid #ddd;
            border-radius: 6px;
            padding: 12px;
            background: white;
        }}
        
        .hp-label {{
            font-size: 11px;
            color: #7f8c8d;
            text-transform: uppercase;
            margin-bottom: 5px;
        }}
        
        .hp-value {{
            font-size: 24px;
            font-weight: bold;
            color: #2c3e50;
        }}
        
        .hp-input {{
            width: 100%;
            border: none;
            border-bottom: 1px solid #ddd;
            padding: 5px;
            text-align: center;
            font-size: 20px;
            background: transparent;
        }}
        
        .attacks-section {{
            margin-top: 15px;
        }}
        
        .attacks-table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 10px;
        }}
        
        .attacks-table th {{
            background: #4a90e2;
            color: white;
            padding: 8px;
            text-align: left;
            font-size: 12px;
            text-transform: uppercase;
        }}
        
        .attacks-table td {{
            padding: 8px;
            border: 1px solid #ddd;
        }}
        
        .attacks-table input {{
            width: 100%;
            border: 1px solid #ddd;
            padding: 5px;
            border-radius: 3px;
            font-size: 13px;
        }}
        
        .textarea-field {{
            width: 100%;
            min-height: 150px;
            border: 1px solid #ddd;
            padding: 10px;
            border-radius: 4px;
            font-size: 13px;
            font-family: inherit;
            resize: vertical;
        }}
        
        .large-textarea {{
            min-height: 300px;
        }}
        
        .class-level-section {{
            display: flex;
            gap: 15px;
            align-items: center;
            margin-bottom: 15px;
        }}
        
        .class-input {{
            flex: 1;
            border: 1px solid #ddd;
            padding: 8px;
            border-radius: 4px;
            font-size: 14px;
        }}
        
        .level-box {{
            border: 2px solid #4a90e2;
            border-radius: 8px;
            padding: 15px 25px;
            text-align: center;
            background: white;
        }}
        
        .level-label {{
            font-size: 11px;
            color: #7f8c8d;
            text-transform: uppercase;
            margin-bottom: 5px;
        }}
        
        .level-value {{
            font-size: 32px;
            font-weight: bold;
            color: #4a90e2;
        }}
        
        .level-input {{
            width: 80px;
            border: none;
            border-bottom: 2px solid #4a90e2;
            padding: 5px;
            text-align: center;
            font-size: 28px;
            background: transparent;
            font-weight: bold;
            color: #4a90e2;
        }}
        
        .proficiency-box {{
            border: 1px solid #ddd;
            border-radius: 6px;
            padding: 10px;
            text-align: center;
            background: white;
        }}
        
        .proficiency-input {{
            width: 60px;
            border: none;
            border-bottom: 1px solid #ddd;
            padding: 3px;
            text-align: center;
            font-size: 16px;
            background: transparent;
            font-weight: bold;
        }}
        
        .death-saves {{
            display: flex;
            flex-direction: column;
            gap: 10px;
        }}
        
        .death-save-row {{
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        
        .death-save-label {{
            font-size: 12px;
            font-weight: bold;
            min-width: 80px;
        }}
        
        .death-save-circles {{
            display: flex;
            gap: 8px;
        }}
        
        .death-save-circle {{
            width: 20px;
            height: 20px;
            border: 2px solid #333;
            border-radius: 50%;
            cursor: pointer;
        }}
        
        .death-save-circle.checked {{
            background: #333;
        }}
        
        .hit-dice-section {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 10px;
        }}
        
        .hit-dice-box {{
            border: 1px solid #ddd;
            border-radius: 6px;
            padding: 10px;
            background: white;
        }}
        
        .hit-dice-label {{
            font-size: 11px;
            color: #7f8c8d;
            text-transform: uppercase;
            margin-bottom: 5px;
        }}
        
        .hit-dice-input {{
            width: 100%;
            border: none;
            border-bottom: 1px solid #ddd;
            padding: 3px;
            text-align: center;
            font-size: 14px;
            background: transparent;
        }}
        
        .visual-box {{
            border: 2px dashed #ddd;
            border-radius: 6px;
            padding: 40px;
            text-align: center;
            color: #999;
            min-height: 200px;
            background: #fafafa;
        }}
        
        .visual-label {{
            font-size: 14px;
            font-weight: bold;
            color: #7f8c8d;
            text-transform: uppercase;
            margin-bottom: 10px;
        }}
        
        .visual-textarea {{
            width: 100%;
            min-height: 150px;
            border: 1px solid #ddd;
            padding: 10px;
            border-radius: 4px;
            font-size: 13px;
            font-family: inherit;
            resize: vertical;
        }}
        
        @media print {{
            @page {{
                size: A4 landscape;
                margin: 10mm;
            }}
            body {{
                background: white;
                padding: 0;
            }}
            .character-sheet {{
                box-shadow: none;
                padding: 20px;
                max-width: 100%;
            }}
        }}
    </style>
</head>
<body>
    <div class="character-sheet">
        <!-- Header Section -->
        <div class="header-section">
            <div>
                <input type="text" class="character-name" name="character_name" value="{get_value('name', 'Character Name')}" placeholder="Character Name" style="border: none; border-bottom: 2px solid #4a90e2; padding: 5px; font-size: 32px; font-weight: bold; width: 400px;">
            </div>
            <div class="basic-info">
                <div class="info-field">
                    <span class="info-label">Race</span>
                    <input type="text" class="info-input" name="race" value="{get_value('race')}" placeholder="Race">
                </div>
                <div class="info-field">
                    <span class="info-label">Age</span>
                    <input type="text" class="info-input" name="age" value="" placeholder="Age">
                </div>
                <div class="info-field">
                    <span class="info-label">Background</span>
                    <input type="text" class="info-input" name="background" value="{get_value('background')}" placeholder="Background">
                </div>
                <div class="info-field">
                    <span class="info-label">XP</span>
                    <input type="text" class="info-input" name="xp" value="" placeholder="XP">
                </div>
                <div class="info-field">
                    <span class="info-label">Eyes</span>
                    <input type="text" class="info-input" name="eyes" value="" placeholder="Eyes">
                </div>
                <div class="info-field">
                    <span class="info-label">Hair</span>
                    <input type="text" class="info-input" name="hair" value="" placeholder="Hair">
                </div>
                <div class="info-field">
                    <span class="info-label">Height</span>
                    <input type="text" class="info-input" name="height" value="" placeholder="Height">
                </div>
                <div class="info-field">
                    <span class="info-label">Weight</span>
                    <input type="text" class="info-input" name="weight" value="" placeholder="Weight">
                </div>
            </div>
        </div>
        
        <div class="main-layout">
            <!-- Left Column -->
            <div class="left-column">
                <!-- Visual/Description Box -->
                <div class="section">
                    <div class="visual-label">What I Look Like</div>
                    <textarea class="visual-textarea" name="visual_description" placeholder="Describe your character's appearance..."></textarea>
                </div>
                
                <!-- Class and Level -->
                <div class="class-level-section">
                    <div style="flex: 1;">
                        <span class="info-label">My Class</span>
                        <input type="text" class="class-input" name="class" value="{get_value('class')}" placeholder="Class">
                    </div>
                    <div class="level-box">
                        <div class="level-label">Level</div>
                        <input type="text" class="level-input" name="level" value="{get_value('level')}" placeholder="1">
                    </div>
                </div>
                
                <!-- Proficiency Bonus -->
                <div class="section">
                    <div class="section-title">Proficiency</div>
                    <div class="proficiency-box">
                        <input type="text" class="proficiency-input" name="proficiency_bonus" value="{get_value('proficiency_bonus')}" placeholder="+2">
                    </div>
                </div>
                
                <!-- Inspiration & Passive Perception -->
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 15px;">
                    <div class="section">
                        <div class="section-title">Inspiration</div>
                        <input type="checkbox" class="skill-checkbox" name="inspiration" style="width: 30px; height: 30px;">
                    </div>
                    <div class="section">
                        <div class="section-title">Passive Perception</div>
                        <div class="proficiency-box">
                            <input type="text" class="proficiency-input" name="passive_perception" value=""" + get_value('passive_perception') + """ placeholder="12">
                        </div>
                    </div>
                </div>
                
                <!-- Combat Stats -->
                <div class="section">
                    <div class="section-title">Combat Statistics</div>
                    <div class="combat-stats">
                        <div class="combat-stat-box">
                            <div class="combat-stat-label">Armour</div>
                            <input type="text" class="combat-stat-input" name="ac" value=""" + get_value('ac') + """ placeholder="AC">
                        </div>
                        <div class="combat-stat-box">
                            <div class="combat-stat-label">Initiative</div>
                            <input type="text" class="combat-stat-input" name="initiative" value=""" + get_value('initiative') + """ placeholder="+0">
                        </div>
                        <div class="combat-stat-box">
                            <div class="combat-stat-label">Speed</div>
                            <input type="text" class="combat-stat-input" name="movement" value=""" + get_value('movement') + """ placeholder="30">
                        </div>
                    </div>
                    
                    <!-- HP Section -->
                    <div class="hp-section">
                        <div class="hp-box">
                            <div class="hp-label">Hit Point Maximum</div>
                            <input type="text" class="hp-input" name="max_hp" value=""" + get_value('max_hp') + """ placeholder="HP">
                        </div>
                        <div class="hp-box">
                            <div class="hp-label">Temporary Hit Points</div>
                            <input type="text" class="hp-input" name="temp_hp" value="" placeholder="Temp">
                        </div>
                    </div>
                    
                    <!-- Hit Dice -->
                    <div class="hit-dice-section">
                        <div class="hit-dice-box">
                            <div class="hit-dice-label">Used</div>
                            <input type="text" class="hit-dice-input" name="used_hit_dice" value="" placeholder="0">
                        </div>
                        <div class="hit-dice-box">
                            <div class="hit-dice-label">Total</div>
                            <input type="text" class="hit-dice-input" name="hit_dice" value=""" + get_value('hit_dice_total', '') + ' ' + get_value('hit_die', '') + """ placeholder="4 d6">
                        </div>
                    </div>
                    
                    <!-- Death Saves -->
                    <div class="death-saves">
                        <div class="death-save-row">
                            <div class="death-save-label">Successes</div>
                            <div class="death-save-circles">
                                <div class="death-save-circle" data-type="success" data-index="0"></div>
                                <div class="death-save-circle" data-type="success" data-index="1"></div>
                                <div class="death-save-circle" data-type="success" data-index="2"></div>
                            </div>
                        </div>
                        <div class="death-save-row">
                            <div class="death-save-label">Failures</div>
                            <div class="death-save-circles">
                                <div class="death-save-circle" data-type="failure" data-index="0"></div>
                                <div class="death-save-circle" data-type="failure" data-index="1"></div>
                                <div class="death-save-circle" data-type="failure" data-index="2"></div>
                            </div>
                        </div>
                    </div>
                </div>
                
                <!-- Attacks -->
                <div class="section attacks-section">
                    <div class="section-title">Attacks</div>
                    <table class="attacks-table">
                        <thead>
                            <tr>
                                <th>Name</th>
                                <th>ATK Bonus</th>
                                <th>Damage</th>
                            </tr>
                        </thead>
                        <tbody>
"""
    
    # Add weapon rows - gebruik alle weapons, geen limiet
    for i, weapon in enumerate(weapons, 1):
        # Format ATK bonus: als het al "1d20 +" bevat, gebruik het zoals het is, anders voeg toe
        atk_bonus = weapon.get('atk_bonus', '')
        atk_display = f"1d20 + {atk_bonus}" if atk_bonus and not atk_bonus.startswith('1d20') else (atk_bonus if atk_bonus else '1d20 +')
        html_content += f"""
                            <tr>
                                <td><input type="text" name="weapon_name_{i}" value="{weapon.get('name', '')}" placeholder="Weapon Name"></td>
                                <td><input type="text" name="weapon_atk_{i}" value="{atk_display}" placeholder="1d20 +"></td>
                                <td><input type="text" name="weapon_damage_{i}" value="{weapon.get('damage', '')}" placeholder="Damage"></td>
                            </tr>
"""
    
    html_content += """
                        </tbody>
                    </table>
                </div>
                
                <!-- Other Combat Stuff -->
                <div class="section">
                    <div class="section-title">Other Combat Stuff</div>
                    <textarea class="textarea-field" name="other_combat_stuff" placeholder="Spellcasting, bonus actions, special abilities...">""" + other_combat_stuff + """</textarea>
                </div>
            </div>
            
            <!-- Center Column -->
            <div class="center-column">
                <!-- Ability Scores -->
                <div class="section">
                    <div class="section-title">Ability Scores</div>
                    <div class="ability-scores">
"""
    
    # Add ability scores
    for key, info in abilities.items():
        bonus = ability_modifiers.get(key, '')
        save = get_value(f'{key}_save', bonus)  # Use save if available, else use bonus
        html_content += f"""
                        <div class="ability-box">
                            <div class="ability-name">{info['name']}</div>
                            <div class="ability-bonus">
                                <input type="text" class="ability-input" name="{key}_bonus" value="{bonus}" placeholder="+0" style="font-size: 20px;">
                            </div>
                            <div class="ability-save">
                                Save: <input type="text" class="ability-save-input" name="{key}_save" value="{save}" placeholder="+0">
                            </div>
                        </div>
"""
    
    html_content += """
                    </div>
                </div>
                
                <!-- Skills -->
                <div class="section">
                    <div class="section-title">Skills</div>
                    <div class="skills-list">
"""
    
    # Add skills
    for skill in skills:
        skill_key = skill.lower().replace(' ', '_')
        skill_score = get_value(skill_key, '')
        skill_prof = is_checked(f'{skill_key}_prof')
        html_content += f"""
                        <div class="skill-row">
                            <input type="checkbox" class="skill-checkbox" name="{skill_key}_prof" {skill_prof}>
                            <span class="skill-modifier">1d20</span>
                            <input type="text" class="skill-input" name="{skill_key}_score" value="{skill_score}" placeholder="+0">
                            <span class="skill-name">{skill.upper()}</span>
                        </div>
"""
    
    html_content += """
                    </div>
                </div>
            </div>
            
            <!-- Right Column -->
            <div class="right-column">
                <!-- Stuff I Can Do 01 -->
                <div class="section">
                    <textarea class="textarea-field large-textarea" name="stuff_i_can_do_01" placeholder="Saving throws, defenses, senses...">""" + stuff_01 + """</textarea>
                </div>
                
                <!-- Stuff I Can Do 02 -->
                <div class="section">
                    <textarea class="textarea-field large-textarea" name="stuff_i_can_do_02" placeholder="Proficiencies, training...">""" + stuff_02 + """</textarea>
                </div>
            </div>
        </div>
    </div>
    
    <script>
        // Death save circles toggle
        document.querySelectorAll('.death-save-circle').forEach(circle => {{
            circle.addEventListener('click', function() {{
                this.classList.toggle('checked');
            }});
        }});
        
        // Auto-save functionality (optional - can be enhanced)
        let autoSaveTimeout;
        document.querySelectorAll('input, textarea').forEach(field => {{
            field.addEventListener('input', function() {{
                clearTimeout(autoSaveTimeout);
                autoSaveTimeout = setTimeout(() => {{
                    // Auto-save could be implemented here
                    console.log('Auto-save triggered');
                }}, 2000);
            }});
        }});
    </script>
</body>
</html>
"""
    
    # Write HTML file
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"HTML character sheet gegenereerd: {output_path}")

def main():
    """Main functie"""
    parser = argparse.ArgumentParser(
        description='Genereer een HTML character sheet van een D&D 5e input PDF.'
    )
    parser.add_argument('input_file', help='Input PDF bestand')
    parser.add_argument('-o', '--output', help='Output HTML bestand (optioneel, default: input_naam.html)')
    
    args = parser.parse_args()
    input_file = args.input_file
    output_file = args.output
    
    # Controleer of bestand bestaat
    if not Path(input_file).exists():
        print(f"Fout: Input bestand niet gevonden: {input_file}")
        sys.exit(1)
    
    # Extraheer data
    print(f"Laden van input PDF: {input_file}")
    print("Data extraheren uit PDF...")
    form_data, text = extract_data_from_pdf(input_file)
    
    if not text.strip() and not form_data:
        print("Waarschuwing: Geen data gevonden in PDF. Mogelijk gescande afbeelding.")
        print("OCR is nodig voor dit bestand.")
        sys.exit(1)
    
    # Parse character data
    print("Character data parsen...")
    character_data = parse_character_data(form_data, text)
    
    print(f"\nGevonden character data:")
    for key, value in character_data.items():
        if not isinstance(value, dict) and not isinstance(value, list):
            print(f"  {key}: {value}")
    
    # Bepaal output bestandsnaam
    if not output_file:
        # Gebruik character name voor bestandsnaam (zoals in hoofdscript)
        character_name = character_data.get('name', 'Character')
        # Verwijder ongeldige karakters voor bestandsnamen
        character_name = re.sub(r'[<>:"/\\|?*\n\r\t]', '', character_name)
        character_name = character_name.replace(' ', '_')
        # Beperk lengte
        if len(character_name) > 100:
            character_name = character_name[:100]
        if not character_name or character_name.strip() == '':
            character_name = 'Character'
        
        # Maak output/html directory aan als deze niet bestaat
        output_dir = Path('output') / 'html'
        output_dir.mkdir(parents=True, exist_ok=True)
        
        output_file = output_dir / f"{character_name}.html"
    else:
        # Als output file is opgegeven, zorg dat de directory bestaat
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Genereer HTML
    print(f"\nHTML pagina genereren...")
    generate_html(character_data, output_file)
    
    print(f"\nKlaar! Open {output_file} in je browser.")

if __name__ == "__main__":
    main()
