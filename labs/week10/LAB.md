# Εβδομάδα 10 · Εργαστηριακό σκέλος

Σύνδεση με τη διάλεξη: αναφορά ελαττώματος, η αναφορά ως test, git bisect, delta debugging, 5 Whys και Ishikawa.
Ερωτήματα εργασίας: `assignment/week10.md`.

## Προετοιμασία (πριν το εργαστήριο)

Με ενεργό το venv στη ρίζα του αποθετηρίου του μαθήματος:

```bash
git pull
source .venv/bin/activate                 # Windows: .venv\Scripts\Activate.ps1
pip install -e "foodorder[dev]"
git --version                             # 2.30 ή νεότερο, για το git bisect run
```

Τίποτα από το εργαστήριο δεν γίνεται push στο αποθετήριο του μαθήματος. Τα αντίγραφα που φτιάχνετε (`foodorder/tests/test_incident_w10.py`, `labs/week10/bisect-lab/`) αγνοούνται από το git.

## Μέρος Α (25′) · Αναφορά για το D4 και το test της

Το D4 βρέθηκε την Εβδομάδα 9: όταν η πύλη απορρίπτει την επιστροφή χρημάτων, η ακύρωση ολοκληρώνεται και η επιστροφή χάνεται. Σήμερα το γράφουμε ως αναφορά.

1. Συμπληρώστε τις Ενότητες 1–4 του `templates/w10_incident_report.md` για το D4, με ID `INC-D4`. Ο τίτλος περιγράφει το σύμπτωμα. Το αναμενόμενο προκύπτει από την FR-12 (`labs/week02/SOLVED.md`), όχι από αυτό που «λογικά» θα έπρεπε να γίνει.
2. Γράψτε δύο tests. Το πρώτο καταγράφει τη **σημερινή** συμπεριφορά και περνά. Το δεύτερο γράφει την αναμενόμενη συμπεριφορά της FR-12, μένει `xfail(strict=True)`, και χρειάζεται μια διεπαφή που ακόμη δεν υπάρχει. Ποια προτείνετε;
3. Ανταλλάξτε την αναφορά με την ομάδα δίπλα σας. Μπορούν να αναπαραγάγουν το D4 **μόνο** από την αναφορά, χωρίς να σας ρωτήσουν τίποτα; Σημειώστε ό,τι ρώτησαν: αυτό έλειπε από την αναφορά.

Σύγκριση με το λυμένο παράδειγμα:

```bash
cp labs/week10/test_incident_w10.py foodorder/tests/
cd foodorder
python -m pytest -p no:randomly tests/test_incident_w10.py      # 1 passed, 1 xfailed
cd ..
```

## Μέρος Β (20′) · git bisect

Το `labs/week10/foodorder-history.bundle` είναι το ιστορικό μιας άλλης ομάδας για το foodorder, 31 commits. Στο tag `v1.0` όλα τα tests περνούσαν. Σήμερα ένα αποτυγχάνει.

```bash
cd labs/week10
git clone foodorder-history.bundle bisect-lab
cd bisect-lab
python -m pytest -q                          # 1 failed, 22 passed
git log --oneline | wc -l                    # 31
```

Το αποθετήριο έχει το δικό του `src/`, και το `pyproject.toml` του το βάζει πρώτο στη διαδρομή του pytest. Δεν χρειάζεται εγκατάσταση.

Βρείτε το commit που έσπασε το test, πρώτα με το χέρι για δύο-τρία βήματα, και μετά αυτόματα:

```bash
git bisect start
git bisect bad HEAD
git bisect good v1.0
python -m pytest -q tests/test_pricing.py    # δοκιμή του τρέχοντος commit
git bisect good                              # ή bad, ανάλογα με το αποτέλεσμα
...
git bisect reset

git bisect start HEAD v1.0
git bisect run python -m pytest -q tests/test_pricing.py
git show <commit που βρέθηκε>
git bisect reset
```

Απαντήστε:
- Ποιο είναι το commit, και πόσες εκτελέσεις του test χρειάστηκε ο bisect;
- Τι λέει το μήνυμα του commit, και τι κάνει πραγματικά η αλλαγή; Ταιριάζουν;
- Είναι ελάττωμα, ή αλλαγή τιμής που ξέχασε να ενημερώσει το test; Από πού θα το μαθαίνατε;
- Πόσα commits θα δοκιμάζατε αν πηγαίνατε ένα-ένα από το τέλος;

## Μέρος Γ (15′) · Delta debugging

Το `labs/week10/orders_w10.json` είναι μια συνεδρία της εφαρμογής κινητού: 38 ενέργειες σε ένα καλάθι. Όταν την επαναλαμβάνουμε, το foodorder ρίχνει εξαίρεση.

```bash
python labs/week10/replay_w10.py labs/week10/orders_w10.json
```

Στο `labs/week10/ddmin.py` υπάρχει ο αλγόριθμος ddmin για λίστες. Γράψτε τη συνάρτηση-test και βρείτε την ελάχιστη συνεδρία που αποτυγχάνει:

```python
import json, sys
sys.path.insert(0, "labs/week10")
from ddmin import ddmin
from replay_w10 import replay

actions = json.load(open("labs/week10/orders_w10.json", encoding="utf-8"))

def fails(subset):
    try:
        replay(subset)
        return False
    except Exception:
        return True

print(ddmin(actions, fails, verbose=True))
```

Απαντήστε:
- Ποια είναι η ελάχιστη συνεδρία; Είναι η ίδια αποτυχία με την αρχική; Συγκρίνετε τον τύπο και το μήνυμα της εξαίρεσης.
- Αν όχι, διορθώστε τη `fails` ώστε να αναγνωρίζει **μόνο** την αρχική αποτυχία και ξανατρέξτε. Πόσες ενέργειες μένουν, και πόσες εκτελέσεις χρειάστηκαν;
- Είναι ελάττωμα του foodorder ή κακή είσοδος από την εφαρμογή; Ποια απαίτηση θα το έλεγε;

## Μέρος Δ (20′) · Ανάλυση αιτίου για το D4

Σε ομάδα, για το D4:
- 5 Whys, με τεκμήριο για κάθε απάντηση: απαίτηση, κώδικας, test, ή έγγραφο από τις Εβδομάδες 2–9.
- Διάγραμμα Ishikawa με τις έξι κατηγορίες της διάλεξης. Σε χαρτί ή σε οποιοδήποτε εργαλείο.
- Μία διορθωτική και μία προληπτική ενέργεια, με υπεύθυνο ρόλο.

Συγκρίνετε με το `labs/week10/SOLVED.md` μετά το μάθημα. Πού καταλήξατε σε διαφορετική ριζική αιτία; Είναι και οι δύο υπερασπίσιμες;
