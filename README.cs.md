<p align="center">
  <img src="custom_components/inels_rpc/brand/icon@2x.png" alt="InelsForHass" width="128">
</p>

<h1 align="center">InelsForHass</h1>

<p align="center">
  Integrace chytré elektroinstalace <b>iNELS BUS</b> od ELKO EP do Home Assistantu,<br>
  připojená přes iNELS <b>Connection Server</b> protokolem XML-RPC.
</p>

<p align="center">
  <a href="https://github.com/JH-Soft-Technology/InelsForHass/releases"><img src="https://img.shields.io/github/v/release/JH-Soft-Technology/InelsForHass?color=41BDF5" alt="Release"></a>
  <a href="https://hacs.xyz"><img src="https://img.shields.io/badge/HACS-Custom-41BDF5" alt="HACS"></a>
  <img src="https://img.shields.io/badge/Home%20Assistant-2025.3%2B-41BDF5" alt="Home Assistant">
  <a href="https://github.com/JH-Soft-Technology/InelsForHass/actions/workflows/validate.yml"><img src="https://github.com/JH-Soft-Technology/InelsForHass/actions/workflows/validate.yml/badge.svg" alt="Validate"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/JH-Soft-Technology/InelsForHass" alt="Licence"></a>
</p>

<p align="center">🌐 <a href="README.md">English version</a></p>

---

## ✨ Co umí

| Platforma | Zařízení iNELS | Co dostanete |
|---|---|---|
| 💡 `light` | spínaná a stmívaná světla | zapnutí/vypnutí, jas u stmívačů |
| 🔌 `switch` | relé, zásuvky, brány a garážová vrata | zapnutí/vypnutí |
| 🪟 `cover` | rolety a žaluzie | otevřít, zavřít, zastavit, naklopit lamely (`shutters_v2`) |
| 🔘 `button` | `shutters_v2` se samostatnou proměnnou `Scene` | Aktivovat scénu žaluzie |
| 🌡️ `climate` | regulátory vytápění místností (`heat-control`) | aktuální a žádaná teplota, úroveň topení jako preset |
| 📈 `sensor` | regulátory vytápění místností | teplota místnosti s historií a statistikami |
| 📟 `sensor` | proměnné z `export.pub` mimo místnosti (např. nástěnné ovladače WSB3) | teplota, vlhkost nebo jiná hodnota, viz [Senzory z export.pub](#-senzory-z-exportpub) |

- Nastavení z UI (config flow), bez YAML.
- Lokální dotazování každých 5 s, bez cloudu.
- Používá knihovnu [`pyinels`](https://github.com/JH-Soft-Technology/pyinels).

**Plánováno:** meteostanice, rádio Lara.

---

## 🧭 Jak to funguje

```
Home Assistant ──XML-RPC──▶ iNELS Connection Server ──▶ centrální jednotka (CU3) ──▶ zařízení na sběrnici
                 :8001
```

Integrace komunikuje s **iNELS Connection Serverem**, ne přímo s centrální jednotkou. Vidí všechna zařízení a proměnné, které Connection Server publikuje z projektu iNELS IDM (`export.pub`). V PLC se nic měnit nemusí.

---

## 🚀 Instalace

### 1. Instalace přes HACS

[![Otevřít repozitář v HACS ve vašem Home Assistantu.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=JH-Soft-Technology&repository=InelsForHass&category=integration)

Nebo ručně: **HACS → ⋮ → Vlastní repozitáře** → `https://github.com/JH-Soft-Technology/InelsForHass`, typ **Integrace** → stáhnout **Inels over XMLRPC** → restartovat Home Assistant.

<details><summary>Ruční instalace bez HACS</summary>

Zkopírujte `custom_components/inels_rpc` do `/config/custom_components/` a restartujte Home Assistant.
</details>

### 2. Přidání integrace

[![Začít nastavovat integraci ve vašem Home Assistantu.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=inels_rpc)

**Nastavení → Zařízení a služby → Přidat integraci → Inels over XMLRPC** a vyplňte:

| Pole | Příklad | Poznámka |
|---|---|---|
| Adresa | `192.168.1.10` | IP adresa nebo název Connection Serveru; `http://` se doplní automaticky (hodnota s `http://` se přijme také) |
| Port | `8001` | XML-RPC port Connection Serveru (výchozí `8001`) |
| Centrální jednotka | `CU3` | typ centrální jednotky (výchozí `CU3`) |

Stejný Connection Server (adresa a port) lze přidat jen jednou.

### Změna adresy

Když Connection Server dostane novou IP adresu nebo port, otevřete **Nastavení → Zařízení a služby → Inels over XMLRPC → ⋮ → Změnit nastavení**. Před uložením se ověří spojení; entity, jejich ID i historie zůstanou zachované.

### Přechod z verze 0.4.x

- Stávající položka se převede automaticky, nic není potřeba nastavovat znovu.
- **ID entit se nemění**, automatizace, skripty i nástěnky fungují dál.
- **Zobrazované názvy** se nově řídí pravidly Home Assistantu: hlavní entita zařízení má název zařízení, senzor teploty se zobrazuje jako `<regulátor> Teplota v místnosti` (dříve `<regulátor> temperature`). Názvy, které jste si sami změnili, zůstanou.
- V registru zařízení je jako model uveden typ zařízení iNELS (`light`, `switch`, `door`, `shutters`, `shutters_v2`, `heat-control`) a výrobce ELKO EP.
- Model žaluzie a atribut `inels_source_type` uvádějí formát z Connection Serveru. Pokud oba formáty používají stejnou dvojici proměnných pohybu, zůstane jedna entita s původním ID a modelem `shutters_v2` i bez naklápění nebo scény.
- Rolety už nehlásí vymyšlenou polohu (centrální jednotka ji nezná), takže po restartu není zablokované tlačítko Zavřít.

---

## 🌡️ Vytápění

Každý regulátor místnosti v iNELS se v HA objeví jako entita `climate` (režim `heat`) a k tomu `sensor` teploty místnosti.

| Proměnná iNELS | Použití |
|---|---|
| `<místnost>_Temperature` | aktuální teplota |
| `<místnost>_StateTH` | žádaná teplota (jen pro čtení) |
| `<místnost>_StateM/U/N/K` | aktivní úroveň topení |
| `<místnost>_VM/VU/VN/VK` | přepnutí úrovně topení |

**Presety = úrovně topení iNELS:**

| Preset | Úroveň iNELS |
|---|---|
| Minimum | Minimum |
| Útlum | Útlum |
| Normál | Normál |
| Komfort | Komfort |

- **Žádaná teplota se zobrazuje, ale nedá se nastavit přímo.** Centrální jednotka ji počítá z aktivní úrovně a teploty úrovní se nastavují v iNELS IDM. Pokus o změnu v Home Assistantu skončí chybou s výzvou zvolit preset. Výběr presetu zapíše `<místnost>_V<úroveň>=1`, změna se projeví zhruba do 10 sekund.
- **Časové programy iNELS běží dál.** Preset zvolený z Home Assistantu platí jen do další změny v programu.
- Stav ventilů ani poptávku po teple Connection Server nepublikuje, nejsou proto k dispozici.

> [!TIP]
> Každá změna presetu je zápis do centrální jednotky. Když úrovně přepínáte automatizací, zapisujte jen při skutečné změně a použijte hysterezi a minimální interval.

> [!NOTE]
> Pokud proměnné úrovní regulátoru nejsou exportované, integrace čte jen teploty.

---

## 📟 Senzory z export.pub

Integrace hledá zařízení podle místností v projektu IDM. Hodnoty, které v žádné místnosti nejsou, například **teploty a vlhkosti z nástěnných ovladačů WSB3**, Connection Server přesto publikuje v `export.pub` a podle názvu proměnné je lze přidat jako senzory.

1. **Najděte názvy.** Otevřete administraci Connection Serveru (`http://<server>:8080`) → **Configuration → CU config** a podívejte se do `export.pub`. Každý řádek začíná názvem proměnné:

   ```
   Temperature_obyvacka Y B 17104901 REAL PUB_INOUT
   Humidity_kupelna1 Y B 17104905 REAL PUB_INOUT
   ```

2. **Zadejte je.** **Nastavení → Zařízení a služby → Inels over XMLRPC → Konfigurovat** a zadejte jeden název na řádek, přesně jako v `export.pub` (např. `Temperature_obyvacka`). Prázdné řádky a duplicity se ignorují. Každý název se ověří na Connection Serveru; názvy, které nepublikuje, se vypíšou a nic se neuloží, dokud je neopravíte.
3. Integrace se znovu načte a vytvoří senzory v zařízení **iNELS proměnné**.

Typ senzoru se určí podle názvu (na velikosti písmen nezáleží, slovo může být na začátku i na konci názvu):

| Název | Senzor | Jednotka |
|---|---|---|
| `Temperature_*`, `Teplota_*`, `*_Temperature`, `*_Teplota` | teplota | °C |
| `Humidity_*`, `Vlhkost_*`, `*_Humidity`, `*_Vlhkost` | vlhkost | % |
| cokoli jiného | hodnota tak, jak je (čísla s historií a statistikami) | žádná |

`Temperature_obyvacka` se zobrazí jako **Teplota obyvacka**, `Pocet_pruchodu` jako **Pocet pruchodu**.

- Proměnné se čtou ve stejném dotazu jako zařízení, každých 5 sekund.
- Proměnná, kterou Connection Server přestane publikovat, je **nedostupná** (do logu jde jedno varování). Jakmile ji opět publikuje, vrátí se do 10 minut, nebo hned po znovunačtení integrace.
- Odebráním názvu v **Konfigurovat** se odebere jeho senzor; odebráním všech zmizí i zařízení **iNELS proměnné**.
- Senzory jen čtou, do proměnných se nic nezapisuje.

---

## 🔄 Aktualizace dat a nedostupnost

- Seznam zařízení se načte jednou při startu integrace. Hodnoty všech zařízení se pak čtou každých **5 sekund** jedním požadavkem.
- Příkazy se odesílají postupně, jeden po druhém. Odeslaný stav se zobrazí hned a drží se, dokud ho nepotvrdí čtení z jednotky (nejvýš 6 s, u presetů topení 20 s), takže entita neproblikává, než centrální jednotka změnu provede.
- Každé volání Connection Serveru má časový limit 10 sekund, zaseknutý server tak nezablokuje Home Assistant.
- Zařízení, jehož proměnnou Connection Server nepublikuje, se přeskočí (s varováním v logu) a nerozbije celou platformu.
- Když Connection Server při startu Home Assistantu neodpovídá, integrace se zkouší nastavit znovu automaticky. Když přestane odpovídat později, všechny její entity přejdou do stavu **nedostupné** a vrátí se po prvním úspěšném čtení; výpadek se zaloguje jednou.
- Příkaz, který se nepodaří doručit, zobrazí v UI chybu (a zastaví krok automatizace), místo aby se tiše ztratil.

### Nová a odebraná zařízení

- **Nová zařízení** publikovaná Connection Serverem se objeví po znovunačtení integrace (**⋮ → Znovu načíst**) nebo po restartu Home Assistantu.
- Zařízení, která Connection Server už nepublikuje, se při dalším startu nebo znovunačtení automaticky odeberou. Takové zařízení jde smazat i ručně na jeho stránce.

---

## ⚠️ Známá omezení

- Volba **Zastavit žaluzie opačným povelem** v nastavení platí pro všechny žaluzie této integrace. Zapněte ji jen tehdy, když opačný povel v obou směrech zastaví pohyb a směrové bity zůstávají aktivní za jízdy. STOP načte aktuální směr a při klidu nic neodešle. Při zpoždění dat nebo změně stavu mezi čtením a zápisem se žaluzie může rozjet.
- Poloha žaluzií ani úhel lamel nejsou známy. U `shutters_v2` se podle dostupných směrů zobrazí akce `cover.open_cover_tilt` (`Tilt_Up`) a `cover.close_cover_tilt` (`Tilt_Down`). Každé volání odešle jeden povel. Délku impulzu a vynulování musí zajistit centrální jednotka.
- Pokud mají záznamy se stejnou dvojicí proměnných pro pohyb různé povely pro náklon v jednom směru, integrace vypne pouze tento směr. Po opravě přiřazení v Connection Serveru integraci znovu načtěte.
- **Aktivovat scénu žaluzie** zapíše jednou `1` do proměnné `Scene` (na některých serverech `tear`). Akci určuje centrální jednotka, která musí zajistit i vynulování. Před použitím ověřte nastavení scény. Tlačítko se nezobrazí, pokud proměnná chybí, záznamy si odporují nebo ji používá více žaluzií, pohyb či náklon.
- Žádaná teplota topení je jen pro čtení (viz [Vytápění](#️-vytápění)).
- Integrace se dotazuje periodicky; změny provedené jinde (vypínače, aplikace iNELS) se projeví do 5 sekund.
- Podporovány jsou jen typy zařízení uvedené v sekci [Co umí](#-co-umí).

---

## 🛠️ Řešení potíží

- **Nepovedlo se připojit:** zkontrolujte adresu a port a že je XML-RPC port Connection Serveru z Home Assistantu dostupný.
- **Diagnostika:** **Nastavení → Zařízení a služby → Inels over XMLRPC → ⋮ → Stáhnout diagnostiku** uloží soubor s nastavením integrace (bez adresy serveru), seznamem zařízení (typ, id, název, místnost) a jejich posledními hodnotami. Přiložte ho k issue.
- **Chybí zařízení:** integrace vidí jen to, co Connection Server publikuje. Zkontrolujte zařízení v `export.pub` (administrace Connection Serveru → Configuration → CU config).
- **Ladicí log:**

  ```yaml
  logger:
    logs:
      custom_components.inels_rpc: debug
      pyinels: debug
  ```

---

## 🗑️ Odebrání integrace

1. **Nastavení → Zařízení a služby → Inels over XMLRPC → ⋮ → Smazat.** Tím se odebere položka se všemi zařízeními a entitami. V iNELS se nic nemění.
2. Pokud jste instalovali přes HACS: **HACS → Inels over XMLRPC → ⋮ → Odebrat**. U ruční instalace smažte `/config/custom_components/inels_rpc`.
3. Restartujte Home Assistant.

---

## 🐞 Chyby a návrhy

Narazili jste na chybu nebo vám chybí zařízení? [Založte issue](https://github.com/JH-Soft-Technology/InelsForHass/issues) a přiložte verzi Home Assistantu, verzi integrace a ladicí log.

## 📄 Licence

[MIT](LICENSE). iNELS je ochranná známka společnosti ELKO EP, s.r.o. Projekt není s ELKO EP spojen ani jím schválen.

<p align="center">
  <a href="https://www.buymeacoffee.com/jhoralek"><img src="https://img.shields.io/badge/Buy%20me%20a%20coffee-FFDD00?logo=buymeacoffee&logoColor=black" alt="Buy me a coffee"></a>
</p>
