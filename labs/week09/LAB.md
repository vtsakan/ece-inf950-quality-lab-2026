# Εβδομάδα 9 · Εργαστηριακό σκέλος

Σύνδεση με τη διάλεξη: έλεγχος ολοκλήρωσης, HTTP API με FastAPI και TestClient, σενάρια αποτυχίας εξαρτήσεων, contract testing, ανάλυση επίπτωσης και επιλογή regression tests.
Ερωτήματα εργασίας: `assignment/week09.md`.

## Προετοιμασία (πριν το εργαστήριο)

Με ενεργό το venv στη ρίζα του αποθετηρίου του μαθήματος:

```bash
git pull
source .venv/bin/activate                 # Windows: .venv\Scripts\Activate.ps1
pip install -e "foodorder[dev]"           # φέρνει και τα fastapi, httpx
python -c "import fastapi, httpx; print('fastapi', fastapi.__version__)"
```

Με νεότερες εκδόσεις του Starlette το pytest δείχνει την προειδοποίηση `StarletteDeprecationWarning: Using httpx … install httpx2`. Δεν επηρεάζει τα αποτελέσματα· φεύγει με `pip install httpx2`.

## Τα 45 λεπτά

Όλα τα βήματα γίνονται στο foodorder. Τίποτα από αυτά δεν γίνεται push στο αποθετήριο του μαθήματος.

**0–5'. Σημείο αναφοράς.**

```bash
cp labs/week09/api.py foodorder/src/foodorder/api.py
cp labs/week06/test_blackbox_w06.py labs/week07/test_whitebox_w07.py foodorder/tests/
cd foodorder
python -m pytest -p no:randomly                      # 6 failed, 58 passed
```

Το `api.py` είναι το λεπτό API της διάλεξης. Διαβάστε το: ποια είναι τα endpoints, ποιες εξαρτήσεις δηλώνονται με `Depends`, και ποια εξαίρεση γίνεται ποιος κωδικός. Τα 6 failed είναι, όπως πάντα, τα D1–D3.

**5–20'. API tests.** Στο `foodorder/tests/test_api_w09.py`:

- fixture `client` με `TestClient`, που καθαρίζει τα `CARTS` και `ORDERS` και αντικαθιστά πύλη, εστιατόριο και ρολόι (12:00, εκτός happy hour)· η **ίδια** πύλη για όλο το test,
- κύριο σενάριο: προσθήκη, ολοκλήρωση, 201, και ότι η πύλη χρεώθηκε το ποσό της απάντησης,
- απόρριψη κάρτας (402, FR-10), άδειο καλάθι (400), κλειστό εστιατόριο (409, καμία χρέωση), λάθος μορφή (422, με `parametrize`),
- ακύρωση από κάθε κατάσταση με `parametrize`, με τον πίνακα μεταβάσεων της Εβδομάδας 6. Ποια περίπτωση αποτυγχάνει; Σημειώστε τη `xfail(strict=True)`.

**20–30'. Σενάρια αποτυχίας της πύλης.**

1. Πύλη που απορρίπτει την επιστροφή: `class RefundFailsGateway(SandboxGateway)` με `refund` που επιστρέφει `False`. Ακυρώστε μια παραγγελία. Τι λέει η απάντηση; Τι ζητά η FR-12 (`labs/week02/SOLVED.md`); Γράψτε το test από την απαίτηση.
2. Πύλη που δεν απαντά: `create_autospec(SandboxGateway, instance=True)` με `authorize.side_effect = ConnectionError()`. Με τον προεπιλεγμένο `TestClient` η εξαίρεση φτάνει στο test· με `TestClient(api.app, raise_server_exceptions=False)` βλέπετε τι παίρνει ο πελάτης. Καμία απαίτηση δεν ορίζει τον κωδικό. Τι μπορείτε όμως να ελέγξετε ότι **δεν** συνέβη;

**30–40'. Contract test.** Στο `foodorder/tests/test_contract_w09.py` γράψτε ένα δικό σας `FakeGateway`, όσο πιο σύντομο γίνεται, και ένα fixture `gateway` με `params=[SandboxGateway, FakeGateway]`. Γράψτε το συμβόλαιο: τι υποθέτουν το `CheckoutService` και το `Order` για την πύλη. Τρέξτε το. Περνά το fake σας; Αν όχι, ποια tests του βήματος 2 και 3 δεν θα μπορούσαν ποτέ να αποτύχουν με αυτό το fake;

**40–45'. Αλλαγή απαίτησης και επιλογή tests.** Το εστιατόριο ζητά: «δωρεάν αποστολή από 20,00 € αντί για 15,00 €» (FR-03). Πριν αλλάξετε τον κώδικα, γράψτε ποια tests περιμένετε να αποτύχουν. Μετά:

```bash
python -m pytest -p no:randomly --req FR-03        # μόνο τα tests με req("FR-03")
sed -i 's/Decimal("15.00")/Decimal("20.00")/' src/foodorder/pricing.py
python -m pytest -p no:randomly --req FR-03
python -m pytest -p no:randomly -rf                 # όλα
git checkout -- src/foodorder/pricing.py
cd ..
```

Πόσες νέες αποτυχίες έδωσε η επιλογή και πόσες η πλήρης εκτέλεση; Ποιες είχατε προβλέψει; Συγκρίνετε με το `SOLVED.md`, Ενότητα 7. Σε macOS το `sed -i` θέλει `sed -i ''`.

Τα αντίγραφα (`api.py`, `test_*_w06/07/09.py`) αγνοούνται από το `.gitignore`. Για να τρέξετε το λυμένο: `cp labs/week09/test_api_w09.py labs/week09/test_contract_w09.py foodorder/tests/`.

## Χρήσιμες επιλογές

- `--req FR-03`: μόνο τα tests με αυτή την απαίτηση. Το hook βρίσκεται στο `foodorder/tests/conftest.py` και μπορεί να δοθεί πολλές φορές.
- `TestClient(app, raise_server_exceptions=False)`: βλέπετε την απάντηση 500 αντί για την εξαίρεση.
- `app.dependency_overrides[εξάρτηση] = lambda: αντικείμενο`: αντικατάσταση μόνο για τα tests. Καθαρίζετε με `app.dependency_overrides.clear()`.
- `client.get("/openapi.json").json()`: η προδιαγραφή που παράγει το FastAPI.
- `pytest.param(..., marks=pytest.mark.xfail(strict=True, reason="D3"))`: μία περίπτωση του `parametrize` ως αναμενόμενη αποτυχία.

## Συχνά λάθη

- Διαφορετική πύλη στο checkout και στην ακύρωση: η επιστροφή δεν βρίσκει τη χρέωση και φαίνεται σαν ελάττωμα.
- `dependency_overrides` που δεν καθαρίζεται: επηρεάζει το επόμενο test.
- Έλεγχος μόνο του κωδικού κατάστασης, χωρίς σώμα και χωρίς παρενέργειες.
- Αναμενόμενη τιμή από αυτό που απαντά το API («επιστρέφει 500, άρα 500»), όταν υπάρχει απαίτηση που λέει κάτι άλλο.
- Fake που λέει πάντα «ναι»: τα tests περνούν, αλλά δεν ελέγχουν τίποτα για την αποτυχία.
