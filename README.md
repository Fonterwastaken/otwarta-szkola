# Skedio V2 — School workspace preview

**Synthetic demonstration only. Do not enter real pupil data.**

V2 combines the teacher's lesson and class workspaces, grades, parent/student daily workflows, messaging, calendar and school operations. The release candidate and its acceptance gates are documented in [V2 status](docs/V2_STATUS.md), [Package A QA](docs/QA_PACKAGE_A.md) and [final release checklist](docs/FINAL_RELEASE_CHECKLIST.md). All required engineering and external review gates must pass before sharing an exact candidate. Free hosting is a synthetic, ephemeral preview, not a production school journal.

## Historical RC2 deployment notes

RC2 adds a zero-cost Render deployment profile, managed-origin checks, Secure cookies, a bounded scheduler and a fresh isolated database on every process start. See [free deployment](docs/FREE_DEPLOYMENT.md), [current status](docs/STATUS.md) and [release gates](docs/RELEASE_GATES.md).

```sh
python server.py --public-demo --db preview.sqlite3
python release_check.py
python release_check.py --full
python publish_repo.py --checkout ../otwarta-szkola-github-rc2 --push
```

Render: connect the public repository after rights-holder approval and green CI, create a Blueprint from `main` using `render.yaml`, and confirm the only resource is a Free web service. The real onrender.com URL is assigned by the provider. No public deployment has been executed by this package.

## Historical notes (superseded where inconsistent)

# Skedio v0.8 — School workflow completeness

Synthetic engineering preview only. Incremental upgrade from v0.7. Adds versioned curriculum topics linked to actual lessons, school-defined forms with one/two-stage decisions, scoped schedule optimization with fixed lessons even in the bounded fallback, guardian access changes and session revocation, controlled demonstration document sharing, and opt-in scanner-gated PDF/DOCX/XLSX attachments. No real pupil data, public deployment or legal authorization.

```sh
python server.py --public-demo --db preview.sqlite3
python release_check.py
SKEDIO_DOM_TEST=1 python -m unittest discover -s tests -p test_dom_browser.py -v
python release_check.py --full
```

See [current status](docs/STATUS.md), [release gates](docs/RELEASE_GATES.md), [API](docs/API.md), [deployment](docs/DEPLOYMENT.md). Binary uploads are disabled by default; do not enable them on a public host without a reviewed scanner/storage architecture. A passing local check does not waive external release gates.

## Earlier releases

# Skedio v0.7 — School workflows and release hardening

Incremental update of v0.6. New: linked grade retakes and frozen point thresholds, atomic batch lessons/excuses, unequal A/B teaching loads, capacity diagnostics and variant metrics, organization preview, conservative pupil departure, mailbox search and keyboard navigation. Targeted authentication/revision queries, no duplicate table scan on writes, indexed SQLite WAL and bounded HTTP workers. Synthetic data only. No official journal, live hosting or external integration claim.

Start: `python server.py --public-demo --db preview.sqlite3` (local only). Run `SKEDIO_DOM_TEST=1 python release_check.py` for local checks. See [status](docs/STATUS.md), [API](docs/API.md), [release gates](docs/RELEASE_GATES.md) and [deployment](docs/DEPLOYMENT.md).

# Skedio v0.6 — Reliable workflows

Latest update: durable synthetic-only drafts, overlapping-group assessment planning with edit/cancel and notification categories, browser DOM tests, local concurrent preview smoke and restricted TLS staging configuration. Run `python server.py --public-demo --db preview.sqlite3` for isolated local preview. See `docs/STATUS.md` and `docs/DEPLOYMENT.md`. Synthetic data only. No production authorization. The prior README follows.

# Aktualizacja v0.5 — UX i izolowane demo

Uruchom `python server.py --public-demo --db preview.sqlite3` (wyłącznie dane syntetyczne), aby każdy odwiedzający miał osobną kopię szkoły. Standardowe `python server.py` zachowuje lokalny tryb demonstracyjny. Nowości: tygodnie A/B, załączniki TXT, odzyskiwanie szkiców w bieżącej karcie, odświeżanie bez przerywania edycji, poprawki dla grup oraz scenariusz benchmarku 800 uczniów. Zobacz [STATUS.md](docs/STATUS.md) i [DEPLOYMENT.md](docs/DEPLOYMENT.md). Nie publikuj surowego serwera HTTP ani nie używaj prawdziwych danych. Nie jest to oficjalny dziennik.

# Skedio — Otwarta Szkoła

**Szkoła, prościej.** Responsywny, polskojęzyczny demonstrator v0.5 systemu szkolnego, z działającym API i trwałym zapisem danych. Bez zewnętrznych usług, kont komercyjnych i opłat.

> **DEMO / wyłącznie dane syntetyczne.** W trybie demo przełącznik ról umożliwia zalogowanie się do fikcyjnych kont; istnieje również zamknięty tryb testowy z hasłem. Nie jest to system uwierzytelniania produkcyjnego. Nie wystawiać do publicznego internetu z rzeczywistymi danymi. Nie jest to jeszcze oficjalny dziennik zgodny z przepisami MEN.

## Uruchomienie

Wymagany Python 3.11+. Brak dodatkowych zależności runtime.

```bash
python server.py
```

Otwórz `http://127.0.0.1:8000`. Na Windows można użyć `py server.py`. Baza `skedio-demo.sqlite3` powstaje automatycznie przy pierwszym uruchomieniu. Domyślne wiązanie to adres lokalny. Można wskazać `--port 8080` lub `--db /ścieżka/demo.sqlite`. Aby odtworzyć dane początkowe, zatrzymaj serwer i usuń wyłącznie plik bazy demonstracyjnej.

### Przejście przez produkt

1. Wybierz nauczyciela, otwórz Dziennik i uzupełnij odbytą lekcję. W Ocenach dopisz wynik dla Aleksandra Mazura.
2. Przełącz na ucznia, otwórz Wyniki i sprawdź opublikowaną ocenę. Przejdź do szczegółów przedmiotu i symulatora.
3. Przełącz na rodzica, wybierz dziecko, otwórz frekwencję i wyślij wniosek o usprawiedliwienie.
4. W roli dyrekcji rozpatrz wniosek. Sprawdź zmianę frekwencji u rodzica. W Zastępstwach zgłoś nieobecność nauczyciela, wybierz dostępnego zastępcę i opublikuj zmianę niedokumentowanej jeszcze lekcji.
5. W osobnej świeżej bazie uruchom generator planu, przejrzyj propozycję i opublikuj od kolejnego tygodnia. Domyślnie działa ograniczony solver demonstracyjny; opcjonalny adapter OR-Tools CP-SAT wymaga instalacji zależności.
6. W sekretariacie dodaj fikcyjnego ucznia, zaimportuj CSV i przygotuj szkic zaświadczenia. Sprawdź historię zmian w roli administratora.

## Struktura

- `web/` — responsywny interfejs, bez zależności od CDN; jasny/ciemny motyw i większa typografia.
- `server.py` — HTTP API, trwałe sesje testowe, projekcje danych wg ról, transakcyjny zapis SQLite i walidacja operacji.
- `domain.py` — kalkulacje, walidacja harmonogramu i ograniczony solver.
- `seed.py` — fikcyjna szkoła, 2 klasy, 8 uczniów, 5 nauczycieli, 38 lekcji tygodniowo, 10 kont demonstracyjnych (6 ról) w świeżej bazie.
- `tests/` — testy domenowe, API i opcjonalne testy Chromium.
- `docs/` — stan implementacji i wymagania przed wdrożeniem.

## Testy

```bash
python -m unittest discover -s tests -v
node --check web/app.js
```

Opcjonalne testy przeglądarkowe (Python Playwright + Chromium):

```bash
pip install playwright
python -m playwright install chromium
SKEDIO_BROWSER_TEST=1 python -m unittest discover -s tests -p test_browser.py -v
```

PowerShell: `$env:SKEDIO_BROWSER_TEST='1'`. Można wskazać `CHROMIUM_PATH`. Testy uruchamiają własny serwer i tymczasową bazę.

## Licencja i publikacja

Projekt przeznaczony do publicznego rozwoju open source. Rekomendowana licencja docelowa: EUPL-1.2, wymagająca formalnego potwierdzenia przez właścicieli praw przed publikacją. Zob. `docs/OPEN_SOURCE.md`. Domyślny runtime nie wymaga zewnętrznych bibliotek; opcjonalne integracje mają osobną listę zależności. Nie umieszczać baz danych ani sekretów w Git.

## Status

Nie jest to kompletna implementacja wcześniejszej specyfikacji produkcyjnej. Zob. `docs/STATUS.md` — w szczególności wymagania dotyczące bezpieczeństwa, migracji, archiwizacji i integracji państwowych pozostają otwarte. Nie używać prawdziwych danych uczniów.

## Nowości v0.2

Nowe funkcje znajdują się w zakładce **Organizacja i narzędzia**. Plan pozwala przechodzić między tygodniami. Powiadomienia wewnętrzne są dostępne pod dzwonkiem. Przed aktualizacją istniejącej bazy utwórz prywatną kopię (`python backup.py skedio-demo.sqlite3 backup.sqlite3`); przy pierwszym uruchomieniu nowej wersji rekordy z v0.1 zostaną skopiowane do tabel encji. Stara tabela zostaje jako źródło migracji; nie wracaj na stary serwer po zapisach v0.2.

### Zamknięty test logowania i izolacji szkół

```bash
python server.py --db test.sqlite --create-tenant szkola-b
python server.py --db test.sqlite --tenant szkola-b --set-password student
python server.py --db test.sqlite --authenticated-test
```

Użyj identyfikatora `szkola-b`, loginu `student` i ustawionego hasła. Hasło jest wprowadzane w terminalu, nie w argumentach. Powtórz ustawienie hasła dla innych kont, jeżeli potrzebujesz testu innych ról. Wszystkie szkoły mają fikcyjne dane. W tym trybie przełącznik ról demonstracyjnych jest wyłączony. Nie traktować tego jako produkcyjnego uwierzytelniania; w szczególności nie wystawiać serwera stdlib na publiczny internet.

### Opcjonalny solver i baza

```bash
pip install -r requirements-optional.txt
python server.py --db postgresql://USER:PASSWORD@localhost/skedio_test
```

Użyj wyłącznie dedykowanej testowej bazy. Przykład DSN to placeholder, nie prawdziwy sekret. Instalacja OR-Tools włącza CP-SAT; bez niego działa ograniczony solver. Pełny tryb Docker: `docker build --build-arg FULL=1 -t skedio-test .`. Testy PostgreSQL i CP-SAT są w `tests/test_optional.py` i osobnym jobie CI; nie zostały potwierdzone lokalnie.

### XML i dokumentacja

Eksport XML jest wewnętrzny i **nieoficjalny**. Oficjalne materiały: https://www.gov.pl/web/edukacja/dzienniki-elektroniczne. Walidacja zewnętrznego pliku i zaufanego schematu: `python validate_xml.py plik.xml schemat.xsd` (wymaga lxml). Zaliczenie XSD nie zastępuje wymogów prawnych. Status funkcji i blokery: `docs/STATUS.md`.

## v0.3 — hardening

See [execution runbook](docs/DEPLOYMENT.md) and [current status](docs/STATUS.md). Run `python release_check.py` for local checks and `python release_check.py --full` for full checks in a configured environment. OIDC, PostgreSQL, encrypted backups and CP-SAT are optional and require dependencies. All modes remain synthetic. Previous status retained in `docs/STATUS-v0.2.md`.

## Licensing

Original project software and verification code: [Apache-2.0](LICENSE). Original project-authored research text, diagrams, and documentation for which the project controls rights: [CC BY 4.0](CONTENT-LICENSE.md). Third-party works and imported material retain their own licenses and attribution; see [NOTICE](NOTICE). Licensing is not independent validation or a publication-status change.
