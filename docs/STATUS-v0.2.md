# Skedio v0.2 — stan implementacji, 12.12.2026

**Wyłącznie środowisko syntetyczne. Nie gotowy dziennik produkcyjny.** Rozszerzenie v0.1, bez zastępowania interfejsu. To przyrost funkcji i fundamentów, nie deklaracja zgodności z pełnym P0/P1. Nie używać prawdziwych danych dzieci.

## Etapy i dowody

| Etap | Zaimplementowano | Nadal otwarte |
|---|---|---|
| Dane | Osobne tabele encji, klucze z tenantem, migracja lokalnego agregatu v0.1, testy izolacji SQLite, transakcje | Pełna normalizacja kolumn i relacji, PostgreSQL RLS, migracje schematu, wydajność i test PostgreSQL na rzeczywistym silniku |
| Tożsamość | Osobny tryb hasła scrypt, blokada demonstracyjnego logowania, sesja z tenantem, unieważnienie, limit prób, wylogowanie, kontrola stanu konta | OIDC/MFA, passkeys, weryfikacja tożsamości, odzyskiwanie, zarządzanie rzeczywistymi kontami, trwałe sesje i rozproszony rate limit |
| Plan | Wersje od tygodnia, przegląd tygodni, historia, konfigurator godzin/dostępności/blokad, opcjonalny adapter CP-SAT z kosztami okienek i późnych godzin | OR-Tools nieuruchomiony lokalnie; pełne ograniczenia A/B, kalendarz roku, wyjątki, wiele budynków, heurystyka w trybie bez zależności nie obsługuje blokad ani priorytetów |
| Dziennik | Istniejące lekcje z wersją, dostęp do poprzedniego planu | Dzienniki specjalistyczne, tematy z rozkładów, części lekcji, pełny cykl roku |
| Oceny | Liczbowe, opisowe, punktowe i symbole; klasyfikacja I/II/roczna, szkice, publikacja | Poprawy jako relacja, zachowanie, szkolne skale i progi, pełna klasyfikacja oraz promocja |
| Zastępstwa | Zachowana historia po publikacji nowej wersji, komunikaty, kontrola konfliktów | Optymalizacja zbiorcza, przekładanie, kwalifikacje formalne, rozliczenia |
| Komunikacja | Wątki na poziomie rekordów, odpowiedź, powiadomienia in-app zapisywane transakcyjnie, odczyt, idempotencja w ograniczonym oknie | Web push, załączniki, pełny widok wątków, masowa komunikacja i godziny ciszy, niezależna kolejka dostarczania |
| Uczeń/rodzic | Materiały tekstowe, konsultacje, klasyfikacja, dotychczasowe symulatory i formalności | Widgety, załączniki, potwierdzanie zgód, dostęp po pełnoletności, reguły opieki, dostępność z testami użytkowników |
| Sekretariat | Próbny import z raportem i zatwierdzeniem, wniosek przeniesienia do klasy i jego aktywacja, historia | Pełna kartoteka, rekrutacja, międzyplacówkowe przeniesienia, świadectwa i arkusze ocen |
| Dokumentacja | Migawka roku z SHA-256, blokada zapisów wybranych rekordów, wewnętrzny XML, walidator pod dostarczone XSD, kopia SQLite i test odczytu | Oficjalny eksport MEN, XSLT, podpisy, polityki retencji, zamknięcie/promocja i następny rok, pełna procedura archiwizacji |
| Integracje | Kontrakt adaptera i mechanizm uzgodnień źródeł, profil szkoły | Rzeczywiste SIO/RSPO, Węzeł Krajowy, mObywatel, Junior; brak dostępu formalnego |
| Ciągłość | Service worker wyłącznie statycznego szkieletu, komunikaty offline, ponawianie komend z identyfikatorem, zachowanie otwartego formularza, backup SQLite | Szyfrowane szkice trwałe i synchronizacja offline na zarządzanych urządzeniach, SLO, monitoring, redundancja i testy awaryjne |
| UI | Wspólny design system, nowe widoki i formularze, wyszukiwarka mobilna, nawigacja tygodnia, powiadomienia | Testy Chromium/WebKit/Firefox, realne urządzenia, WCAG, UX w szkole |

## Decyzje architektoniczne

Python/HTML/JS pozostaje podstawą demonstratora. Warstwa `storage.py` rozdziela kolekcje na tabele, ale treść rekordów nadal jest JSON. Nie jest to w pełni znormalizowana docelowa baza. Postgres jest opcjonalnym adapterem, nie potwierdzonym wdrożeniem. OR-Tools jest opcjonalny; bez niego zachowujemy mały solver v0.1 z uczciwym komunikatem, że optimum nie zostało udowodnione. Uwierzytelnianie hasłem służy wyłącznie zamkniętym testom syntetycznym. Dane są izolowane przez klucz tenant i serwerowy kontekst sesji, nie przez PostgreSQL RLS.

## Wynik testów lokalnych

28 testów zaliczonych, 3 pominięte w zwykłym zestawie (Chromium, CP-SAT, PostgreSQL). Osobna próba Chromium zakończyła się błędem polityki środowiska przed otwarciem aplikacji. Kontrola składni wszystkich trzech plików JavaScript zaliczona. CI nie zostało uruchomione na GitHubie.

## Aktualne blokery

- GitHub `Fonterwastaken/otwarta-szkola`: ponowiona próba zapisu zwróciła HTTP 403 (Resource not accessible by integration). Kod nie jest opublikowany.
- Pakiety `ortools` i `psycopg` nie są dostępne w lokalnym indeksie pakietów; testy z rzeczywistymi zależnościami są przygotowane w CI, ale nie zostały uruchomione.
- Chromium: `net::ERR_BLOCKED_BY_ADMINISTRATOR` przy otwieraniu lokalnego serwera. Nie potwierdzono poprawności wszystkich interakcji frontendowych ani responsywności. Nie obchodzimy blokady środowiska.
- Oficjalne materiały MEN są dostępne na https://www.gov.pl/web/edukacja/dzienniki-elektroniczne, ale pobranie załącznika ZIP z 4.09.2026 nie powiodło się. Wewnętrzny XML **nie jest** XML MEN. Walidator wymaga dostarczenia zaufanego XSD, a mapowanie eksportu pozostaje otwarte.
- Brak formalnego dostępu do systemów państwowych i uzgodnionych procesów szkoły. Brak niezależnego audytu, DPIA, pentestu i potwierdzenia licencji.

## Kolejność pozostałych prac

1. Uruchomić CI w repozytorium i naprawić ewentualne regresje UI; przetestować CP-SAT oraz Postgres, rozbudować relacyjny schemat i RLS.
2. Domknąć pełny kalendarz i ograniczenia planu, klasyfikację i rok szkolny, prawdziwe przepływy sekretariatu zgodnie z ustaleniami szkoły.
3. Włączyć aktualne oficjalne XSD/XSLT, pełne mapowanie i walidację, podpisy i archiwizację, procedury migracji/wyjścia. Nie używać wewnętrznego XML jako oficjalnego.
4. Zintegrować zatwierdzony IdP, polityki opiekunów i uprawnień, niezależny audyt bezpieczeństwa, szyfrowanie, retencję, monitorowanie, test odtworzenia PostgreSQL i ciągłość.
5. Testować z nauczycielami na danych syntetycznych, udokumentować wyniki, uzyskać formalne dopuszczenie do pilotażu i zapewnić operatora. Integracje publiczne tylko po uzyskaniu dostępu.
