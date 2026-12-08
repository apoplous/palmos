# Palmos

Step sequencer και sampler για το REAPER (JSFX), φτιαγμένο για trap beats. Δουλεύει σαν το channel rack του FL Studio, με rolls, τρίπλες, 808 με glide, εφέ ανά κανάλι, song mode και βιβλιοθήκη patterns.

🇬🇧 [English](README.md)

![Palmos v0.9.0](media/palmos-v0.9.0-screen.png)

Τρέχουσα έκδοση: **v0.9.0** · [apoplous.tech](https://apoplous.tech)

Το Palmos το σχεδιάζει, το κατευθύνει και το δοκιμάζει ο apoplous· ο κώδικας γράφεται με τη βοήθεια AI.

## Αρχεία

| Αρχείο | Τι είναι |
|---|---|
| `Palmos.jsfx` | Το plugin |
| `Palmos_Helper.lua` | Script για το REAPER: εξαγωγή σε MIDI στο timeline και βιβλιοθήκη patterns στον δίσκο, κοινή για όλα τα projects |
| `test/` | Interpreter EEL2 σε Python και οι δοκιμές κάθε έκδοσης |
| `test/fixtures/` | Παλιές εκδόσεις, για τις δοκιμές συμβατότητας των projects |
| `media/` | Screenshots και δείγματα ήχου |
| `standalone/` | Palmos Standalone: portable πρόγραμμα για Windows που τρέχει το Palmos χωρίς REAPER |

## Εγκατάσταση

**Άμεση λήψη (v0.8.1):** [Palmos_v0.8.1.jsfx](https://github.com/apoplous/palmos/releases/download/palmos-0.8.1-standalone-0.1.1/Palmos_v0.8.1.jsfx) · [Palmos_Helper_v0.4.0.lua](https://github.com/apoplous/palmos/releases/download/palmos-0.8.1-standalone-0.1.1/Palmos_Helper_v0.4.0.lua) (προαιρετικό) · [Palmos_Standalone_v0.1.1.exe](https://github.com/apoplous/palmos/releases/download/palmos-0.8.1-standalone-0.1.1/Palmos_Standalone_v0.1.1.exe) (Windows, χωρίς REAPER) · παλιότερες εκδόσεις: [Releases](../../releases)

### Με το ReaPack (προτείνεται: εγκατάσταση και ενημερώσεις με ένα κλικ)

1. Αν δεν το έχεις, εγκατάστησε το [ReaPack](https://reapack.com).
2. **Extensions > ReaPack > Import repositories...**, επικόλλησε τη διεύθυνση και πάτα OK:
   ```
   https://github.com/apoplous/palmos/raw/main/index.xml
   ```
3. **Extensions > ReaPack > Browse packages**, ψάξε `Palmos`, δεξί κλικ στο **Palmos - step sequencer and sampler** (και στο **Palmos Helper**, αν θες εξαγωγή MIDI και κοινή βιβλιοθήκη) > **Install**, και μετά **Apply**.
4. Πρόσθεσε σε ένα track το FX **JS: Palmos Step Sequencer**. Το helper είναι στη λίστα Actions ως **Script: Palmos_Helper.lua**· τρέξ' το μία φορά σε κάθε session.

Οι νέες εκδόσεις έρχονται με **Extensions > ReaPack > Synchronize packages**.

### Με το χέρι

1. Στο REAPER: **Options > Show REAPER resource path in explorer/finder**.
2. Αντέγραψε το `Palmos.jsfx` στον φάκελο **Effects**.
3. Πρόσθεσε σε ένα track το FX **JS: Palmos Step Sequencer** (F5 στη λίστα αν δεν φαίνεται).
4. Προαιρετικά, για εξαγωγή σε MIDI και κοινή βιβλιοθήκη patterns: αντέγραψε το `Palmos_Helper.lua` στον φάκελο **Scripts**, φόρτωσέ το από **Actions > New action > Load ReaScript** και τρέξ' το μία φορά σε κάθε session.

Στις εκδόσεις που μοιράζονται, τα αρχεία έχουν την έκδοση στο όνομα (π.χ. `Palmos_v0.8.0.jsfx`). Στο repository το όνομα μένει σταθερό και οι εκδόσεις είναι git tags.

## Τι κάνει

- Βήματα με roll οποιασδήποτε πυκνότητας, span, τρίπλες και κάθε tuplet. Ένταση, τόνος, φίλτρο και pan για κάθε χτύπημα.
- Κανάλια sampler (δικά σου αρχεία ή 20 ενσωματωμένοι ήχοι) και κανάλια MIDI out για εξωτερικά όργανα.
- 808 με slide και glide, κλίμακα (KEY / SCALE / SNAP), round robin, decay και start ανά βήμα.
- Ανά κανάλι: EQ 6 μπαντών, drive, compressor με sidechain, humanize. Κοινό plate reverb και delay.
- Patterns A–H, song mode, fills, grooves, polymeter.
- RANDOM BEAT, έτοιμα patterns και δική σου βιβλιοθήκη patterns.
- Τόνος σε cents, μετρονόμος, ηχογράφηση από MIDI keyboard: ένα πλήκτρο ανά κανάλι ή νότες στο επιλεγμένο κανάλι (808), προσθέτει σε κάθε λούπα.
- Κυματομορφή κάθε sample με START (κλικ για να το ορίσεις), ATTACK και DECAY.
- Undo / redo, εξαγωγή σε MIDI στο timeline, οδηγός και tooltips μέσα στο plugin.

## Δοκιμές

Οι δοκιμές τρέχουν το plugin σε έναν interpreter EEL2 γραμμένο σε Python (`test/eel.py`), χωρίς REAPER. Χρειάζονται Python 3 με `numpy`, `Pillow` και `lupa` (για το script Lua).

```
cd test
python3 static_check.py ../Palmos.jsfx
python3 t_v08_undo.py
```

Το `static_check.py` ψάχνει λάθη που το REAPER δεν συγχωρεί: ονόματα που διαφέρουν μόνο σε κεφαλαία, συναρτήσεις πριν οριστούν, `<<` / `>>` κ.ά. Κάθε `t_*.py` τυπώνει `PASS` / `FAIL` ανά έλεγχο και στο τέλος `FAILS: none` αν όλα πέρασαν.

## Εκδόσεις

| Έκδοση | Τι προστέθηκε |
|---|---|
| v0.9.0 | Τόνος σε cents (Shift / Ctrl + σύρσιμο σε μπάρες pitch, κουτιά PITCH και knob PITCH, ή πληκτρολόγηση π.χ. 0.35), μετρονόμος (MET), KEYS: λειτουργία NOTES (παίζεις και γράφεις 808 από MIDI keyboard), κυματομορφή με START / DECAY στην καρτέλα SOUND, μεγαλύτερος οδηγός με κύλιση, γράμματα που διαβάζονται και σε μικρό παράθυρο, VELOCITY στα MIDI OUT έως 200% και στην εξαγωγή MIDI |
| v0.8.1 | Στο Palmos Standalone: τέμπο και μέτρο πάντα δικά του (χωρίς PROJECT / OWN). Καμία αλλαγή στο REAPER |
| v0.8.0 | Undo / redo, έτοιμα patterns και βιβλιοθήκη, 20 ενσωματωμένοι ήχοι, Palmos_Helper (αντικαθιστά το Palmos_MIDI_Export), διόρθωση: τα ενσωματωμένα 808 είναι C |
| v0.7.0 | Song mode, FILL, grooves, κλίμακα, round robin, decay / start ανά βήμα |
| v0.6.0 | EQ, drive, compressor, humanize, reverb, delay, RANDOM BEAT |
| v0.5.0 | Οδηγός χρήσης, TIPS, εξαγωγή σε MIDI |

## Άδεια

Το Palmos είναι ελεύθερο λογισμικό με άδεια GNU GPL v3 ή νεότερη: μπορείς να το χρησιμοποιείς, να το αλλάζεις και να το μοιράζεσαι, αρκεί ό,τι μοιράζεσαι να μένει κι αυτό ανοιχτό. Δεν συνοδεύεται από καμία εγγύηση. Δες το [LICENSE](LICENSE) και, για τις βιβλιοθήκες του standalone, το [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Λήψη: από τα [Releases](../../releases). Το `Palmos_Standalone_v….exe` δεν είναι ακόμα ψηφιακά υπογεγραμμένο. Αν τα Windows πουν «Τα Windows προστάτευσαν τον υπολογιστή σας», πάτα **Περισσότερες πληροφορίες** και μετά **Εκτέλεση οπωσδήποτε**. Αν το μπλοκάρει ο **Έξυπνος έλεγχος εφαρμογών** των Windows 11, δεν υπάρχει εξαίρεση: χρησιμοποίησε το Palmos στο REAPER μέχρι να βγει υπογεγραμμένη έκδοση. Για να ελέγξεις ότι το αρχείο είναι αυτό που έφτιαξε το repository, σύγκρινε το `Get-FileHash .\Palmos_Standalone_v0.1.1.exe` (PowerShell) με την τιμή `sha256:` δίπλα στο αρχείο στα Releases.

Η πολιτική ψηφιακής υπογραφής και το απόρρητο: [CODE_SIGNING_POLICY.md](CODE_SIGNING_POLICY.md).

© 2026 apoplous.tech
