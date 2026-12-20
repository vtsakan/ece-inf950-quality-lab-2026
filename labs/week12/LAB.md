# Εβδομάδα 12 · Εργαστηριακό σκέλος

Σύνδεση με τη διάλεξη: ροή CI και quality gate, mutation testing, property-based testing, δίκτυα Petri και γράφος προσβασιμότητας.
Ερωτήματα εργασίας: `assignment/week12.md`.

Όλα τα μέρη γίνονται στο `foodorder` και στα παραδείγματα της διάλεξης. Τα εργαλεία που χρησιμοποιείτε (`local_ci.py`, `minimut.py`, `petri.py`, `make_net.py`) είναι στο `assignment/week12/tools/`, γιατί θα τα χρειαστείτε και στην εργασία.

## Προετοιμασία (πριν το εργαστήριο)

Με ενεργό το venv στη ρίζα του αποθετηρίου του μαθήματος:

```bash
git pull
source .venv/bin/activate                 # Windows: .venv\Scripts\Activate.ps1
pip install -e "foodorder[dev]"
pip install hypothesis mypy bandit pip-audit pyyaml
git clone labs/week10/foodorder-history.bundle labs/week12/mut-lab
git -C labs/week12/mut-lab checkout v1.0
```

Το `labs/week12/mut-lab/` είναι ο κλώνος του ιστορικού της Εβδομάδας 10, στο tag `v1.0`. Αγνοείται από το git, όπως και το `labs/week12/results/`.

Προαιρετικά: [Graphviz](https://graphviz.org/download/), για να δείτε τους γράφους του Μέρους Δ ως εικόνα.

## Μέρος Α (25′) · Ροή ποιότητας για το foodorder

**1. Διαβάστε τη ροή.** Ανοίξτε το `labs/week12/foodorder_quality.yml`.
- Πότε τρέχει; Τι θα γινόταν αν έλειπε το `pull_request`;
- Γιατί δύο εκδόσεις της Python; Τι κάνουν τα `permissions` και το `concurrency`;
- Γιατί μόνο το τελευταίο βήμα έχει `if: always()`;

**2. Ελέγξτε δύο ροές χωρίς να τις τρέξετε.**

```bash
python assignment/week12/tools/local_ci.py labs/week12/bad_ci.yml --lint-only
python assignment/week12/tools/local_ci.py labs/week12/foodorder_quality.yml --lint-only
```

Το `bad_ci.yml` είναι η ροή της προθέρμανσης. Συγκρίνετε όσα βρίσκει το εργαλείο με όσα βρήκατε στη διάλεξη. Τι **δεν** βρίσκει;

**3. Τρέξτε τη ροή όπως θα την έτρεχε ο runner.** Ο runner ξεκινά από καθαρό αντίγραφο του αποθετηρίου και κενό περιβάλλον. Κάντε το ίδιο:

```bash
git clone . ../ci-check
cd ../ci-check
python -m venv .venv-ci
source .venv-ci/bin/activate              # Windows: .venv-ci\Scripts\Activate.ps1
pip install pyyaml
python assignment/week12/tools/local_ci.py labs/week12/foodorder_quality.yml --keep-going
deactivate
cd -                                      # Windows: cd ..\<φάκελος του αποθετηρίου>
```

- Ποια βήματα αποτυγχάνουν, και γιατί; Ποιο από αυτά συνδέεται με γνωστό ελάττωμα του foodorder;
- Τρέξτε τώρα `python -m pytest foodorder/tests` στο **δικό σας** αντίγραφο του αποθετηρίου του μαθήματος. Γιατί το αποτέλεσμα διαφέρει από το καθαρό αντίγραφο;
- Τι κατώφλι κάλυψης θα βάζατε σήμερα για το foodorder, και πώς θα το ανεβάζατε με τον χρόνο; Πρέπει το βήμα DTZ να μπλοκάρει;

**4. Προαιρετικά, στο GitHub.** Σε ένα **δικό σας** αποθετήριο με τον φάκελο `foodorder/` στη ρίζα, αντιγράψτε τη ροή στο `.github/workflows/`. Κάντε push και δείτε την καρτέλα Actions. Μετά ανοίξτε ένα PR που σπάει σκόπιμα ένα test: κοκκινίζει; Δεν κάνετε push στο αποθετήριο του μαθήματος.

## Μέρος Β (15′) · Mutation testing

**1. Δώδεκα μεταλλαγμένα με το χέρι**, τα ίδια με τη διάλεξη:

```bash
python labs/week12/mutate_w12.py labs/week12/mut-lab
```

Μετρήστε και την κάλυψη των ίδιων tests:

```bash
cd labs/week12/mut-lab
python -m pytest -q -p no:randomly --cov=foodorder --cov-branch --cov-report=term
cd ../../..
```

**2. Για κάθε μεταλλαγμένο που επιζεί**, αποφασίστε ποιο από τα τρία ισχύει:
- (α) λείπει test·
- (β) το μεταλλαγμένο είναι ισοδύναμο με τον κώδικα, άρα κανένα test δεν μπορεί να το σκοτώσει·
- (γ) το μεταλλαγμένο είναι **σωστό** και ο κώδικας λάθος.

Χρειάζεστε τις απαιτήσεις στο σχόλιο του `pricing.py` (FR-03, FR-08, FR-09).

**3. Γράψτε tests** στο `labs/week12/mut-lab/tests/test_kill.py`. Το αναμενόμενο αποτέλεσμα βγαίνει από την απαίτηση, όχι από τον κώδικα. Ένα test για ελάττωμα που δεν διορθώνετε τώρα γίνεται `xfail(strict=True)`. Τρέξτε ξανά το `mutate_w12.py`. Τι κάνει το `strict` σε ένα μεταλλαγμένο που **διορθώνει** το ελάττωμα;

**4. Αυτόματα μεταλλαγμένα.** Το `minimut.py` τα παράγει από το συντακτικό δέντρο του αρχείου:

```bash
cd labs/week12/mut-lab
python ../../../assignment/week12/tools/minimut.py src/foodorder/pricing.py --list -- x
python ../../../assignment/week12/tools/minimut.py src/foodorder/pricing.py -- python -m pytest -x -q -p no:randomly
cd ../../..
```

Ποιο μεταλλαγμένο επιζεί ακόμη και μετά τα tests σας; Τι test χρειάζεται;

## Μέρος Γ (15′) · Ιδιότητες με Hypothesis

```bash
python -m pytest labs/week12/test_props_w12.py -p no:randomly --hypothesis-show-statistics
```

Το αρχείο έχει τρεις ιδιότητες:
- **Ιδιότητα 1:** το υποσύνολο του καλαθιού συμφωνεί με ένα απλό μοντέλο. Περνά; Πόσα παραδείγματα δοκίμασε το Hypothesis;
- **Ιδιότητα 2:** ο κανόνας της αποστολής (FR-03). Περνά. Βγάλτε το σχόλιο από τη γραμμή `@example` και τρέξτε ξανά. Τι αλλάζει, και γιατί τα τυχαία παραδείγματα δεν το βρήκαν;
- **Ιδιότητα 3:** «ένα ακόμη προϊόν δεν κάνει ποτέ την παραγγελία φθηνότερη». Αποτυγχάνει. Είναι ελάττωμα του κώδικα ή λάθος ιδιότητα; Τι λέει η FR-03;

Τρέξτε την Ιδιότητα 3 δύο φορές. Βρίσκει πάντα το ίδιο αντιπαράδειγμα; Τι κάνει το `--hypothesis-seed=1`, και τι ο φάκελος `.hypothesis/`;

## Μέρος Δ (20′) · Δίκτυα Petri και γράφος προσβασιμότητας

**1. Το δίκτυο της Lec 9.** Στο `labs/week12/nets/` είναι οι δύο εκδοχές της διάλεξης:

```bash
python assignment/week12/tools/petri.py labs/week12/nets/lec9_opposite.json
python assignment/week12/tools/petri.py labs/week12/nets/lec9_same.json
```

Συγκρίνετε τον αριθμό των καταστάσεων και των ακμών με τη διάλεξη. Ανοίξτε το JSON: πού είναι οι θέσεις, οι μεταβάσεις, τα τόξα, το αρχικό marking; Με Graphviz, ή σε όποιον online viewer του Graphviz προτιμάτε:

```bash
mkdir -p labs/week12/results
python assignment/week12/tools/petri.py labs/week12/nets/lec9_opposite.json --dot labs/week12/results/reach.dot --net-dot labs/week12/results/net.dot
dot -Tpng labs/week12/results/reach.dot -o labs/week12/results/reach.png
```

**2. Παραλλαγές.** Το `make_net.py` φτιάχνει το δίκτυο για διεργασίες που δεσμεύουν πόρους με σειρά:

```bash
python assignment/week12/tools/make_net.py A=DB,Log B=Log,DB > labs/week12/results/n1.json
python assignment/week12/tools/petri.py labs/week12/results/n1.json
```

Πριν τρέξετε καθεμία από τις παρακάτω, **προβλέψτε** αν θα έχει αδιέξοδο:
1. τρεις διεργασίες: `A=DB,Log B=DB,Log C=Log,DB`·
2. τρεις πόροι σε κύκλο: `A=DB,Log B=Log,Printer C=Printer,DB`·
3. τρεις πόροι με την ίδια σειρά για όλους: `A=DB,Log,Printer B=Log,Printer C=DB,Printer`·
4. οι αντίθετες σειρές, αλλά με δύο τεκμήρια στη DB: `A=DB,Log B=Log,DB --capacity DB=2`·
5. οι αντίθετες σειρές, μία φορά η καθεμία: `A=DB,Log B=Log,DB --once`· τι σημαίνει «σκόπιμη τελική κατάσταση»;
6. μία διεργασία που κλειδώνει **δύο φορές** τον ίδιο πόρο: `A=room,room --once`.

Ποια από τις τέσσερις συνθήκες του Coffman σπάει σε κάθε παραλλαγή χωρίς αδιέξοδο; Τι στην Python αντιστοιχεί στην παραλλαγή 6, και πώς αλλάζει το δίκτυο με `threading.RLock`;

**3. Προς την εργασία.** Σχεδιάστε στο χαρτί τις κλειδαριές της δικής σας `create_booking`: ποιους πόρους δεσμεύει, με ποια σειρά, και ποιες άλλες λειτουργίες καλούν τη `create_booking` ενώ κρατούν κάτι;

## Σύνδεση με την εργασία

Στο StudyRoom θα χρειαστείτε:
- τη ροή του Μέρους Α, με τα κατώφλια σας και Python 3.11·
- το `minimut.py` σε ένα module κανόνων·
- δύο ιδιότητες·
- ένα δίκτυο για το κλείδωμα της `create_booking`.

Οι λύσεις είναι στο `SOLVED.md`.
