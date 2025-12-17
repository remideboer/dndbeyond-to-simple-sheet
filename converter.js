// PDF.js worker configuratie
pdfjsLib.GlobalWorkerOptions.workerSrc = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js';

// DOM elementen
const uploadArea = document.getElementById('uploadArea');
const fileInput = document.getElementById('fileInput');
const convertButton = document.getElementById('convertButton');
const statusDiv = document.getElementById('status');
const progressBar = document.getElementById('progressBar');
const progressFill = document.getElementById('progressFill');
const fileInfo = document.getElementById('fileInfo');

let selectedFile = null;
let templatePdfBytes = null;

// Upload area click handler
uploadArea.addEventListener('click', () => fileInput.click());

// File input change handler
fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
        handleFileSelect(e.target.files[0]);
    }
});

// Drag and drop handlers
uploadArea.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadArea.classList.add('dragover');
});

uploadArea.addEventListener('dragleave', () => {
    uploadArea.classList.remove('dragover');
});

uploadArea.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadArea.classList.remove('dragover');
    if (e.dataTransfer.files.length > 0) {
        handleFileSelect(e.dataTransfer.files[0]);
    }
});

// File select handler
async function handleFileSelect(file) {
    if (!file.name.endsWith('.pdf')) {
        showStatus('Alleen PDF bestanden zijn toegestaan', 'error');
        return;
    }

    selectedFile = file;
    fileInfo.textContent = `Geselecteerd: ${file.name} (${(file.size / 1024).toFixed(2)} KB)`;
    fileInfo.style.display = 'block';
    convertButton.disabled = false;
    showStatus('Bestand geselecteerd. Klik op "Converteren" om te beginnen.', 'info');
}

// Status weergave
function showStatus(message, type = 'info') {
    statusDiv.textContent = message;
    statusDiv.className = `status ${type}`;
}

// Progress update
function updateProgress(percent) {
    progressBar.classList.add('active');
    progressFill.style.width = `${percent}%`;
}

// Template PDF laden
async function loadTemplate() {
    try {
        showStatus('Template laden...', 'loading');
        updateProgress(10);
        
        const response = await fetch('template/Beginner_Friendly_Character_Sheet_A4_BW_Form_Fillable.pdf');
        if (!response.ok) {
            throw new Error('Template PDF niet gevonden');
        }
        
        templatePdfBytes = await response.arrayBuffer();
        updateProgress(20);
        return true;
    } catch (error) {
        showStatus(`Fout bij laden template: ${error.message}`, 'error');
        return false;
    }
}

// PDF tekst extraheren
async function extractTextFromPdf(pdfFile) {
    try {
        showStatus('PDF tekst extraheren...', 'loading');
        updateProgress(30);
        
        const arrayBuffer = await pdfFile.arrayBuffer();
        const pdf = await pdfjsLib.getDocument({ data: arrayBuffer }).promise;
        
        let fullText = '';
        for (let i = 1; i <= pdf.numPages; i++) {
            const page = await pdf.getPage(i);
            const textContent = await page.getTextContent();
            const pageText = textContent.items.map(item => item.str).join(' ');
            fullText += pageText + '\n';
        }
        
        updateProgress(50);
        return fullText;
    } catch (error) {
        throw new Error(`Fout bij tekst extractie: ${error.message}`);
    }
}

// Character data parsen uit tekst
function parseCharacterData(text) {
    const data = {};
    
    // Zoek naar character naam (verschillende patronen)
    const namePatterns = [
        /Character Name[:\s]+([A-Za-z\s]+)/i,
        /Name[:\s]+([A-Za-z\s]+)/i,
        /^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)/m
    ];
    
    for (const pattern of namePatterns) {
        const match = text.match(pattern);
        if (match && match[1]) {
            data.name = match[1].trim();
            break;
        }
    }
    
    // Zoek naar ability scores
    const abilityScores = ['Strength', 'Dexterity', 'Constitution', 'Intelligence', 'Wisdom', 'Charisma'];
    const shortNames = ['STR', 'DEX', 'CON', 'INT', 'WIS', 'CHA'];
    
    abilityScores.forEach((ability, index) => {
        const patterns = [
            new RegExp(`${ability}[\\s:]+(\\d+)`, 'i'),
            new RegExp(`${shortNames[index]}[\\s:]+(\\d+)`, 'i'),
        ];
        
        for (const pattern of patterns) {
            const match = text.match(pattern);
            if (match && match[1]) {
                const score = parseInt(match[1]);
                data[ability.toLowerCase()] = score;
                // Bereken modifier
                data[`${ability.toLowerCase()}Mod`] = Math.floor((score - 10) / 2);
                break;
            }
        }
    });
    
    // Zoek naar level
    const levelMatch = text.match(/Level[:\s]+(\d+)/i);
    if (levelMatch) {
        data.level = levelMatch[1];
    }
    
    // Zoek naar class
    const classMatch = text.match(/Class[:\s]+([A-Za-z\s]+)/i);
    if (classMatch) {
        data.class = classMatch[1].trim();
    }
    
    // Zoek naar race
    const raceMatch = text.match(/Race[:\s]+([A-Za-z\s]+)/i);
    if (raceMatch) {
        data.race = raceMatch[1].trim();
    }
    
    // Zoek naar AC (Armor Class)
    const acMatch = text.match(/AC[:\s]+(\d+)/i);
    if (acMatch) {
        data.ac = acMatch[1];
    }
    
    // Zoek naar HP
    const hpMatch = text.match(/HP[:\s]+(\d+)/i);
    if (hpMatch) {
        data.hp = hpMatch[1];
    }
    
    return data;
}

// Template invullen
async function fillTemplate(characterData) {
    try {
        showStatus('Template invullen...', 'loading');
        updateProgress(60);
        
        const pdfDoc = await PDFLib.PDFDocument.load(templatePdfBytes);
        const form = pdfDoc.getForm();
        
        // Probeer form fields te vinden en in te vullen
        const fields = form.getFields();
        
        // Map character data naar form field namen
        const fieldMapping = {
            'name': characterData.name || '',
            'character name': characterData.name || '',
            'level': characterData.level || '',
            'class': characterData.class || '',
            'race': characterData.race || '',
            'ac': characterData.ac || '',
            'hp': characterData.hp || '',
            'strength': characterData.strength || '',
            'dexterity': characterData.dexterity || '',
            'constitution': characterData.constitution || '',
            'intelligence': characterData.intelligence || '',
            'wisdom': characterData.wisdom || '',
            'charisma': characterData.charisma || '',
        };
        
        // Vul form fields in
        fields.forEach(field => {
            const fieldName = field.getName().toLowerCase();
            
            // Zoek matching field
            for (const [key, value] of Object.entries(fieldMapping)) {
                if (fieldName.includes(key) && value !== '') {
                    try {
                        if (field.constructor.name === 'PDFTextField') {
                            field.setText(String(value));
                        } else if (field.constructor.name === 'PDFDropdown') {
                            // Probeer waarde te selecteren
                            try {
                                field.select(String(value));
                            } catch (e) {
                                // Als selectie faalt, skip
                            }
                        }
                    } catch (e) {
                        console.warn(`Kon field ${fieldName} niet invullen:`, e);
                    }
                }
            }
        });
        
        updateProgress(90);
        
        // Sla PDF op
        const pdfBytes = await pdfDoc.save();
        updateProgress(100);
        
        return pdfBytes;
    } catch (error) {
        throw new Error(`Fout bij invullen template: ${error.message}`);
    }
}

// Download PDF
function downloadPdf(pdfBytes, characterName) {
    const blob = new Blob([pdfBytes], { type: 'application/pdf' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${characterName || 'character'}_converted.pdf`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

// Hoofd conversie functie
async function convertCharacterSheet() {
    if (!selectedFile) {
        showStatus('Selecteer eerst een PDF bestand', 'error');
        return;
    }
    
    try {
        convertButton.disabled = true;
        progressBar.classList.remove('active');
        progressFill.style.width = '0%';
        
        // Laad template
        const templateLoaded = await loadTemplate();
        if (!templateLoaded) {
            convertButton.disabled = false;
            return;
        }
        
        // Extraheer tekst uit input PDF
        const extractedText = await extractTextFromPdf(selectedFile);
        console.log('Geëxtraheerde tekst:', extractedText);
        
        // Parse character data
        showStatus('Character data parsen...', 'loading');
        updateProgress(55);
        const characterData = parseCharacterData(extractedText);
        console.log('Geparste data:', characterData);
        
        if (!characterData.name) {
            showStatus('Waarschuwing: Character naam niet gevonden. Gebruik "Character" als naam.', 'info');
            characterData.name = 'Character';
        }
        
        // Vul template in
        const filledPdfBytes = await fillTemplate(characterData);
        
        // Download resultaat
        downloadPdf(filledPdfBytes, characterData.name);
        
        showStatus(`Succesvol geconverteerd! Bestand gedownload als "${characterData.name}_converted.pdf"`, 'success');
        convertButton.disabled = false;
        
        // Reset na 3 seconden
        setTimeout(() => {
            progressBar.classList.remove('active');
            progressFill.style.width = '0%';
        }, 3000);
        
    } catch (error) {
        showStatus(`Fout: ${error.message}`, 'error');
        console.error('Conversie fout:', error);
        convertButton.disabled = false;
        progressBar.classList.remove('active');
    }
}

// Convert button handler
convertButton.addEventListener('click', convertCharacterSheet);

