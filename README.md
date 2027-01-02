🇮🇹 **Italiano** · 🇬🇧 [English](README.en.md)

> Integrazione per Home Assistant delle centrali Inim Prime e SmartLiving, mantenuta da [Skacco](https://github.com/Skacco).

⭐ Se l'integrazione ti è utile, lascia una stella al repository: aiuta altri a trovarla.

> [!TIP]
> **Pannello Allarme nella barra laterale.** Dopo l'installazione trovi la voce **Allarme** nella barra laterale di Home Assistant: stato e comandi dell'allarme, aree, zone, uscite preferite, termostati, radio, terminali e registro eventi in un'unica pagina, pensata anche per un tablet a parete. Non c'è niente da configurare. → [Pannello Allarme](https://github.com/Skacco/inim-alarm#pannello-allarme)
>
> Preferisci le card di Home Assistant? C'è anche la **plancia automatica** (`strategy: custom:inim-alarm`), da aggiungere alla barra laterale nelle Opzioni. → [Plancia automatica](https://github.com/Skacco/inim-alarm#plancia-automatica)
>
> **Card per le tue plance**, già registrate dall'integrazione: `custom:inim-zone-gauge` (resistenza di un terminale, come il "Tempo reale" di Prime/STUDIO) e `custom:inim-radio-card` (segnale e batteria di un rilevatore radio). → [Terminali](https://github.com/Skacco/inim-alarm#terminali-resistenza-in-tempo-reale) · [Radio](https://github.com/Skacco/inim-alarm#radio-solo-prime-native)

# Introduzione
Questa integrazione personalizzata permette a Home Assistant di comunicare con le centrali di allarme **Inim Prime** e **Inim SmartLiving**.

## Inim Prime — modalità di integrazione
Con le centrali Prime usi **una delle due** modalità di integrazione. La scelta si fa durante la configurazione dell'integrazione.

### Native — protocollo locale (TCP)
Comunica **direttamente con la centrale** sulla porta del protocollo locale (TCP, default **6004**), con cifratura AES. È il canale **veloce e completamente locale**: non passa dal cloud né dalla Web API.
Espone:
- **zone** (stato aperto/chiuso, memorie allarme, esclusione)
- **aree** (stato, inserimento/disinserimento, memorie allarme)
- **uscite** (interruttori)
- **timer**
- **termostati** (sensori di temperatura)
- **tapparelle** (comandate tramite le uscite-comando della centrale)
- **scenari** (un pulsante per scenario + sensore "Scenario attivo")
- **guasti di sistema** e tensione di alimentazione
- **registro eventi** della centrale (tipo, dove e chi, come in PrimeLAN; i comandi da Home Assistant compaiono come utente «Home Assistant»)

Richiede solo la raggiungibilità della porta del protocollo locale e la relativa password. **Non** richiede la scheda PrimeLAN.

### PrimeLAN — Web API ufficiale Inim
Usa la **Web API ufficiale Inim** esposta dalla scheda di rete **PrimeLAN**. Copre zone, aree, uscite, scenari, guasti e registro eventi, e in più:
- **stato GSM** (operatore, potenza segnale, credito)
- **push in tempo reale** (webhook, facoltativo)

Richiede la **scheda di rete PrimeLAN** installata nella centrale.

### Quale scegliere
**Native** è quella consigliata: locale, veloce e completa (zone, aree, uscite, tapparelle, termostati, timer, scenari, guasti e registro). Scegli **PrimeLAN** se non puoi usare il protocollo locale, o se ti servono il push in tempo reale o la regolazione delle uscite dimmerabili.

Le due modalità non si usano più insieme: se avevi Native + PrimeLAN, dalla 1.6.0 resta il Native (vedi le note di rilascio).

## Inim SmartLiving
Centrali **Inim SmartLiving** con scheda **SmartLAN/SI** o **SmartLAN/G**, in locale (porta TCP **5004**): zone, aree con inserimento e disinserimento, esclusione zone, uscite, scenari con scenario attivo e registro eventi. Si sceglie **SmartLiving** all'inizio della configurazione. Il protocollo della SmartLAN/SI **non è cifrato**: non esporre la porta su Internet (in configurazione e nelle opzioni c'è «🌐 Controlla porta SmartLAN»).

- **Zone doppie** (SmartLiving 10100, es. MC200 contatto + inerziale): la seconda zona di un terminale doppio è una zona a sé, con nome, stato, esclusione e memoria.
- **SmartLiving 10100**: anche timer (attivo e abilitato), termostati delle tastiere (temperatura), dispositivi radio (campo e batteria) e Nexus (operatore, segnale, credito, tensione), in sola lettura.
- **Firmware 5.11**: supportate anche le SmartLiving 1050 con firmware 5.11.
- **SmartLAN/SI con «Criptazione dati»**: se in SmartLeague è attiva, spunta **Criptazione dati** nel modulo della SmartLAN/SI e inserisci la stessa password.

## Compatibilità firmware (Prime)
Testata sia con centrali a **firmware 4.x** sia a **firmware 5.x**.

Il progetto è **sviluppato dalla community**, **non affiliato a INIM Electronics**, ed è pensato per **affiancare — non sostituire** il software ufficiale Inim.

# Avvertenze
Questa integrazione è fornita **così com'è** e interagisce con un **sistema di sicurezza/allarme**.
Usala **a tuo rischio** e **non affidarti ad essa come unico sistema di controllo o monitoraggio** della tua centrale.
L'autore **non si assume alcuna responsabilità** per:
- Malfunzionamenti o comportamenti imprevisti
- Eventi mancati o in ritardo
- Stati della centrale errati
- Qualsiasi danno, perdita o problema di sicurezza derivante dall'uso dell'integrazione
- Accessi non autorizzati

Verifica sempre le operazioni critiche direttamente sulla centrale Inim Prime o tramite il software ufficiale Inim.

# Note di sicurezza
- L'implementazione HTTPS di PrimeLAN usa un TLS datato.
- Si consiglia caldamente di usare questa integrazione **solo su una LAN fidata**.
- Non esporre mai la centrale direttamente su Internet.
- **Non inoltrare la porta Native (default 6004) dal router verso Internet.** Chi la raggiunge può comandare la centrale conoscendo solo la password della connessione, che di fabbrica è uguale per tutte le centrali; anche senza conoscerla può far cadere le connessioni di rete della centrale. L'app Inim Home non ha bisogno di quell'inoltro. Per verificarlo c'è il controllo facoltativo nel modulo di connessione (vedi [Configurazione iniziale](#configurazione-iniziale)).

> **Prima di installare**, se non l'hai già fatto, prepara la centrale con Prime/STUDIO: vedi **[Configurazione della centrale Inim Prime](#configurazione-della-centrale-inim-prime)** in fondo a questa pagina.

# Installazione in Home Assistant
È il modo consigliato perché gestisce gli aggiornamenti. Il negozio delle integrazioni è ormai integrato in Home Assistant (Marketplace), quindi non serve installare altro.

[![Apri in Home Assistant il repository nel Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Skacco&repository=inim-alarm&category=integration)

Oppure apri il **Marketplace**, cerca `Inim` (trovi **Inim Alarm (Prime & SmartLiving)**), aprila e premi `DOWNLOAD`. Alla **prima installazione non serve riavviare**: puoi aggiungere subito l'integrazione (vedi sotto). Il riavvio viene richiesto solo per gli **aggiornamenti** successivi.

## Aggiornare dalla 1.6 o precedenti (inim_prime)
Riguarda solo chi ha già l'integrazione installata sotto il vecchio dominio `inim_prime`; chi installa la 2.0 da zero non deve fare niente di speciale. Dalla 2.0 l'integrazione si chiama **Inim Alarm** e il dominio è `inim_alarm` (prima `inim_prime`). Il Marketplace non aggiorna un'integrazione che cambia dominio: mostra «changed its domain… uninstall it and install it again». Ci sono due strade.

### Modo semplice: riparti da zero
Riconfiguri la centrale a mano: perdi opzioni, piantine, preferiti e le automazioni basate sul dispositivo (le automazioni e le plance basate sulle entità restano, se elimini la vecchia integrazione **prima** di aggiungere la nuova).

1. In `Impostazioni` → `Dispositivi e servizi` elimina la vecchia integrazione. Se chiede «Elimina e disinstalla?», qui va bene.
2. Nel Marketplace apri **Inim Alarm**, menu ⋮ → **Disinstalla**, poi **Installa** la 2.0 e riavvia Home Assistant.
3. `Aggiungi integrazione`, cerca `Inim Alarm` e riconfigura la centrale.

### Per non perdere la configurazione: dal terminale
Mantiene opzioni, piantine, preferiti ed entità (stessi entity_id: storico, plance e automazioni restano). **Non usare** *Disinstalla* né *Elimina e disinstalla* finché le centrali sono configurate: cancellerebbero centrali, entità e configurazione.

1. Nel **terminale** (app Terminal & SSH) installa la 2.0 accanto alla vecchia:
   ```
   wget -O /tmp/inim_alarm.zip https://github.com/Skacco/inim-alarm/releases/download/2.0.1/inim_alarm.zip && mkdir -p /config/custom_components/inim_alarm && unzip -o /tmp/inim_alarm.zip -d /config/custom_components/inim_alarm
   ```
2. In `Impostazioni` → `Dispositivi e servizi` apri la vecchia integrazione, menu ⋮ della centrale → **Disattiva** (non eliminarla), poi riavvia Home Assistant. Se resta attiva, al passo 3 esce «Invalid handler specified».
3. `Aggiungi integrazione`, cerca `Inim Alarm` e scegli **Sposta le centrali dalla versione precedente**. Vengono spostati configurazione, opzioni, dispositivi, entità, piantine, preferiti e la plancia della barra laterale.
4. Ora la vecchia integrazione non ha più centrali. Nel Marketplace apri **Inim Alarm**, menu ⋮ → **Disinstalla** (cancella la cartella `custom_components/inim_prime`), poi **Installa** la 2.0 e riavvia: da qui in avanti gli aggiornamenti arrivano dal Marketplace.

Da cambiare a mano:
- le automazioni e gli script che chiamano i servizi `inim_prime.*`: diventano `inim_alarm.*`;
- l'evento `inim_prime_alarm_command_result`: diventa `inim_alarm_alarm_command_result`;
- le plance fatte a mano con `strategy: custom:inim-prime`: diventa `custom:inim-alarm`;
- i link salvati: il pannello `/inim-prime-pannello` diventa `/inim-alarm`, la plancia `/inim-prime` diventa `/inim-alarm-plancia`.

# Configurazione dell'integrazione in Home Assistant
[![Aggiungi l'integrazione al tuo Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=inim_alarm)

Oppure vai in `Impostazioni` → `Dispositivi e servizi` → `Aggiungi integrazione`, cerca `Inim`.

### Scelta della modalità di integrazione
All'inizio scegli quale modalità di integrazione usare: **Solo Native** o **Solo PrimeLAN**.

### Configurazione iniziale
- **Numero di serie** — incollalo (quello copiato da Prime/STUDIO). Non viene verificato dall'integrazione e **non è modificabile in seguito**: identifica l'installazione e determina dove vengono salvati i dati. Se non ce l'hai, un'alternativa è il MAC di rete.
- **Host** — IP o hostname della centrale (riserva un IP statico o un record DNS se usi il DHCP).
- Sezione **Native** (se attivo): porta (default 6004), password del protocollo, eventuale PIN personalizzato.
  - **Controlla se la porta Native è raggiungibile da Internet** (facoltativo, spento di default): all'invio del modulo chiede a un servizio esterno di provare la porta sul tuo indirizzo pubblico. Se la porta risulta raggiungibile, o se il servizio non risponde, il modulo si ferma con un avviso; se è chiusa prosegue. Il campo **Servizio di verifica** indica quale usare (default `https://ifconfig.co`, un server «echoip»). Dopo l'installazione il controllo si fa da **Configura → 🌐 Controlla porta Native**, quando vuoi: mostra il risultato e non cambia niente.
  - Se la centrale non accetta la password, il modulo lo dice: «La centrale non ha accettato la password della connessione Native».
- Sezione **PrimeLAN** (se attivo): `Usa HTTPS` (consigliato) e la `Chiave API` generata in Prime/STUDIO.

Il primo setup chiede **solo la connessione**. Intervalli di scansione, pannello allarme, tapparelle e gli altri parametri partono con valori predefiniti e si regolano in qualsiasi momento dalle **Opzioni** (vedi sotto) — dove i nomi di scenari/aree e i moduli tapparella sono già caricati.
La prima configurazione può richiedere un po': è normale, la centrale Inim Prime non è velocissima 😅.

### Fine setup
Al termine vedrai i dispositivi creati dall'integrazione, che puoi rinominare e assegnare a un'Area. Premi `Fine`.

# Riconfigurazione
Per cambiare host, HTTPS, chiave API, porta/password/PIN o cambiare modalità di integrazione: apri l'integrazione, clicca i tre puntini del dispositivo (nome di default `Inim (numero_di_serie)`) e premi `Riconfigura`.

## Cambiare la password della connessione Native
Passare dalla password predefinita a una personale è consigliato, ma va fatto in quest'ordine:

1. **Disabilita l'integrazione prima di toccare la password**: apri l'integrazione → menù ⋮ → **Disabilita**. È tassativo. Un tentativo di connessione con la password sbagliata può far riavviare la scheda di rete della centrale, che per una decina di secondi chiude **tutte** le connessioni di rete; con l'integrazione attiva succede proprio mentre stai salvando la nuova password.
2. Cambia la password sulla centrale con Prime/STUDIO (da 1 a 16 caratteri). Evita i caratteri speciali.
3. Riabilita l'integrazione. Farà un solo tentativo con la password vecchia, si fermerà e mostrerà in **Riparazioni** l'avviso «La centrale rifiuta la password di connessione»: non continua a riprovare.
4. Apri **Riconfigura**, scrivi la nuova password nella sezione Native e invia. L'integrazione riparte e l'avviso sparisce.

## Dopo modifiche sulla centrale
Quando cambi la configurazione della centrale (aggiungi/rinomini **zone, uscite, aree, scenari, tapparelle**, ecc.) le nuove entità **non** compaiono da sole: dopo aver fatto `Upload` da Prime/STUDIO, in HA apri l'integrazione → menù ⋮ → **Ricarica** (oppure riavvia Home Assistant). Al ricaricamento l'integrazione rilegge la centrale e crea/aggiorna le entità.

# Opzioni
Clicca l'icona dell'ingranaggio accanto alla centrale. Puoi configurare:

## Limite eventi del registro da scaricare
Numero massimo di eventi scaricati quando vengono rilevati nuovi log. Consigliato il valore predefinito; l'integrazione ne scarica automaticamente di più se serve. Non è in tempo reale (il recupero è asincrono).

## Intervalli di scansione
Ogni quanto Home Assistant interroga la centrale (valori più bassi = più traffico). La schermata mostra solo i campi delle modalità configurate:

| Campo | Solo Native | Solo PrimeLAN |
|---|---|---|
| Zone, aree, uscite | ✅ | ✅ |
| Scenari, guasti, eventi | ✅ | ✅ |
| GSM | — | ✅ |

I valori sono in millisecondi; per scenari, guasti, eventi e GSM il minimo è 1000 ms.

⚠️ La modalità **Native** supporta intervalli molto più bassi di PrimeLAN per zone, aree e uscite (polling locale).

## Pannello allarme
L'integrazione crea un'entità `alarm_control_panel` per inserire/disinserire l'impianto. Un comando può essere eseguito in **due modi**, che si differenziano per una cosa importante: cosa succede con **zone/finestre aperte**.

- **Scenario**: attiva uno **scenario** della centrale. Lo scenario applica i **controlli della centrale**, quindi con una zona aperta non auto-escludibile **si rifiuta di armare e avvisa**. È l'equivalente del comportamento di sdomotica.
- **Aree** (via Native): agisce **direttamente sulle aree**, **forzando l'inserimento** (bypassa il controllo dello scenario). Le zone auto-escludibili vengono escluse; quelle non auto-escludibili vengono comunque segnalate/bloccate dalla centrale. È **quasi istantaneo** (tutto locale). Permette di **mescolare le modalità** (alcune aree in Totale, altre in Istantaneo nello stesso comando), cosa che molti scenari non fanno.

### Come si configura
Le opzioni si aprono con un **menù**: *Parametri generali*, *Intervalli di scansione*, *Pannello allarme*, — **solo se la centrale ha moduli tapparella** — *Tapparelle*, e **💾 Salva ed esci**. Ogni sezione modifica una copia in memoria e torna al menù; **niente viene scritto finché non premi «💾 Salva ed esci»**. La **X** in alto chiude senza salvare. Così c'è un solo salvataggio e un solo annulla: tornare indietro non salva mai nulla a metà.

In *Pannello allarme* (con scenari disponibili: Native o PrimeLAN) c'è **una sola schermata con un gruppo per comando**, con gli stessi nomi di Home Assistant e nello stesso ordine (*In casa* / *Fuori casa* / *Notte* / *Vacanza* / *Disattivato*). Ogni gruppo ha:
- una **tendina**: gli **scenari della centrale per nome**, oppure **Aree personalizzate…** (solo se è attiva anche la modalità Native); vuota (la X) = comando non offerto nel pannello;
- subito sotto una **sezione chiusa** «↳ Vacanza: aree personalizzate e uscite» con **una riga per area** (*Disinserito* / Totale / Parziale / Istantaneo) più **Attivazione uscite**. Vale **solo** se nella tendina hai scelto *Aree personalizzate…*; altrimenti viene ignorata.

Vedi subito cosa è impostato per tutti i comandi e fai tutto in una schermata. Premi **«Avanti»** per tornare al menù, dove salvi con **💾 Salva ed esci**. Un'area ha **una sola modalità** per comando (stato doppio impossibile). Nota: Home Assistant non consente di chiamare «Salva» il pulsante di un form, per questo i form usano «Avanti».

Esempio tipico:
- **Fuori casa** → scenario *Acceso giorno* (mantieni l'avviso finestre aperte per l'uso quotidiano)
- **Notte** → scenario *Acceso notte*
- **Vacanza** → *Aree personalizzate…*, poi nella sezione sotto, su ogni area la modalità (es. perimetrali *Totale*, volumetrici interni *Istantaneo*, le altre *Disinserito*) — forza l'inserimento con un mix che gli scenari non replicano
- **Disattivato** → *➜ Tutte le aree disinserite* (consigliato: è il comando più veloce) oppure lo scenario *Spento*

> Solo PrimeLAN → le tendine contengono solo scenari (le aree personalizzate richiedono il Native).

Le aree non elencate restano disinserite. Lo **stato** mostrato in HA: un'area in allarme → *triggered*; altrimenti, se un comando a aree combacia esattamente con lo stato attuale lo mostra, altrimenti vale lo scenario attivo, altrimenti *disinserito*/*custom bypass*.

**Attivazione uscite.** Un comando a aree può anche attivare **una o più uscite** (es. "Chiusura casa" per chiudere le persiane); la centrale rilascia da sola le uscite monostabili. Per i comandi a scenario ci pensa lo scenario stesso, quindi il campo uscite vale solo quando il comando è a aree.

**Zone autoescludibili.** L'attivazione di uno scenario non avviene se una zona autoescludibile è aperta. Se usi zone autoescludibili, configura quel comando con *Aree personalizzate…* (richiede la modalità Native): con la sola PrimeLAN non c'è alternativa.

### Quale pannello viene creato
- **Solo Native** → per ogni comando scegli uno scenario o le aree.
- **Solo PrimeLAN** → solo scenari (senza scenario di disinserimento il pannello non viene creato).

### Pannello allarme con PIN (facoltativo, per un tablet a parete)
Se tieni un tablet sempre acceso in una stanza ad accesso libero, puoi aggiungere un **secondo pannello protetto da PIN**, lasciando quello originale senza PIN per l'uso da telefono.

Attivalo da Opzioni → *Parametri generali* → **Pannello allarme aggiuntivo con PIN** + il campo **PIN**. L'integrazione crea una seconda entità `alarm_control_panel.…_pin` che:
- riflette lo **stesso stato** e usa gli **stessi comandi** del pannello normale;
- chiede il **PIN solo per disinserire** (l'inserimento resta libero); con PIN errato non succede nulla.

Sul **tablet** metti in dashboard la card «Pannello allarme» puntata sull'entità **con PIN**; sul **telefono** usi quella originale. Il PIN è un blocco locale della card, non il codice della centrale.

## Tapparelle
Il modulo tapparella Smart esegue l'intera corsa da un singolo impulso e **non ha stop**: non si pilotano direttamente i relè motore (il modulo si riprende il relè e la discesa non funziona). Si comanda invece tramite le **uscite** della centrale. Durante la corsa puoi inviare un altro comando e la tapparella prende subito il nuovo comando (es. da "apri" a "chiudi" senza aspettare la fine).

**Prerequisito sulla centrale (INIM/SmartLiving).** Prima di configurare l'integrazione devi creare, sulla centrale, delle **uscite su terminali virtuali** — una per ogni posizione che vuoi comandare — e assegnare a ciascuna il relativo **comando di regolazione della tapparella**. Servono **5 uscite per ogni tapparella**, una per comando:

- **Aperto** (apertura totale)
- **Chiuso** (chiusura totale)
- **1/4** (25%)
- **1/2** (50%)
- **3/4** (75%)

Conviene dare a queste uscite nomi riconoscibili (es. "Apri tenda sala", "Chiudi tenda sala", "Tenda sala 1/2", …).

**Configurazione nell'integrazione.** Opzioni → **Tapparelle** (la voce compare solo se la centrale ha moduli tapparella). Il nome di ogni tapparella è preso in automatico dal suo modulo Mod.dom (è il titolo della sezione, non modificabile qui). Per ciascuna scegli l'uscita-comando per ogni posizione: **Aperto** e **Chiuso** sono obbligatorie, **1/4 · 1/2 · 3/4** sono facoltative e, se impostate, abilitano lo slider di posizione. La tendina elenca solo le uscite-comando: i terminali motore grezzi (`Mod.dom XX T03/T04`), usati solo per rilevare le tapparelle, non sono selezionabili. Una tapparella senza i comandi Aperto/Chiuso non viene creata.

**Movimento.** Il modulo non comunica la posizione: dopo ogni comando Home Assistant simula la corsa (17 s in salita, 16,5 s in discesa, in proporzione per 1/4 · 1/2 · 3/4), quindi la tapparella risulta *In apertura / In chiusura* e la posizione scorre fino all'arrivo. Dopo un riavvio la posizione è sconosciuta fino al primo comando.

## Utente per le uscite
Solo Prime Native, firmware 4 e 5. Scegli un utente della centrale: vengono mostrate solo le uscite che quell'utente può comandare, come fa PrimeLAN con il suo utente collegato. Con **Tutte le uscite** non si filtra per utente; in quel caso vengono nascoste le uscite che hanno ancora il nome predefinito della centrale.

## Nascondi aree inutilizzate
Nasconde le aree mai nominate nella centrale (col nome predefinito tipo `AREA 013`) e le loro entità.

## Barra laterale
Due interruttori in *Parametri generali*:
- **Mostra il pannello Allarme nella barra laterale** (acceso di default): il [Pannello Allarme](#pannello-allarme). Con **Nome nella barra laterale** scegli il nome della voce (di default *Allarme*).
- **Mostra anche la plancia automatica nella barra laterale** (spento di default): la [plancia automatica](#plancia-automatica) fatta con le card di Home Assistant, già pronta come voce *Allarme (plancia)*.

Con due o più centrali sullo stesso Home Assistant il pannello è uno solo, con un menu in alto per passare da una all'altra (si riapre sull'ultima scelta). Se preferisci una voce per centrale, accendi **Pagina separata nella barra laterale per questa centrale** nelle opzioni della centrale: ha una voce tutta sua, con il nome scelto in **Nome nella barra laterale** (vuoto: il nome della centrale). L'interruttore compare solo con più di una centrale.

## Push in tempo reale (opzionale, richiede PrimeLAN)
Si appoggia alla funzione **«Gestione Api Http in uscita»** della centrale, che fa parte della Web API **PrimeLAN**: quindi è disponibile solo con la modalità PrimeLAN attiva. Se acceso, la centrale invia gli **eventi** a Home Assistant via **webhook locale**, così zone, aree, uscite e guasti si aggiornano **all'istante** senza aspettare il polling (comodo soprattutto se alzi gli intervalli di scansione per alleggerire la centrale). Il polling resta attivo come riconciliazione.

Come si attiva:
1. Opzioni → *Parametri generali* → **Push in tempo reale (webhook locale)** → salva. L'**URL locale** del webhook compare **in cima** ai Parametri generali (usa l'**IP locale** di HA: la centrale è in LAN).
2. In Prime/STUDIO → **Configurazione PrimeLAN → Web API → «Gestione Api Http in uscita»**, crea le righe, metodo **GET**, senza autenticazione, puntando all'URL del webhook più i parametri. La centrale invia l'indirizzo **così come lo scrivi**: non ci sono variabili né jolly, quindi serve **una riga per ogni oggetto e per ogni evento** (per una zona: una riga per «aperta» e una per «chiusa»), con il numero dell'oggetto scritto a mano.

| Evento | Parametri | Cosa fa l'integrazione |
|---|---|---|
| Zona aperta | `?ev=zone_open&id=<zona>` | zona aperta subito, poi rilettura |
| Zona chiusa | `?ev=zone_close&id=<zona>` | zona chiusa subito, poi rilettura |
| Uscita accesa | `?ev=output&id=<uscita>&state=1` | uscita accesa subito, poi rilettura |
| Uscita spenta | `?ev=output&id=<uscita>&state=0` | uscita spenta subito, poi rilettura |
| Area disinserita | `?ev=disarm&area=<area>` | area disinserita subito, poi rilettura |
| Allarme | `?ev=alarm&area=<area>` | area in allarme subito, poi rilettura |
| Area inserita | `?ev=arm&area=<area>` | solo rilettura (l'indirizzo non dice la modalità) |
| Tamper / guasto / ripristino | `?ev=tamper` / `?ev=fault` / `?ev=fault_restore` | solo rilettura dei guasti |

**Dove leggere i numeri**, negli attributi delle entità:
- `<zona>` → `zone_id`, sul sensore aperto/chiuso della zona;
- `<uscita>` → `output_id`, sull'interruttore dell'uscita;
- `<area>` → `partition_id`, sul sensore «Stato» dell'area.

**«Subito»** vuol dire che lo stato viene preso dall'indirizzo, senza aspettare la centrale: così si vede anche un'uscita che resta accesa meno di un giro di polling (per un impulso servono le due righe, accesa e spenta). La **rilettura** che segue riporta lo stato vero della centrale e corregge una riga scritta male. Se il numero manca o non corrisponde a nessun oggetto, lo stato non viene toccato e parte solo la rilettura.

Di default il webhook accetta solo richieste dalla **LAN** (la centrale lo chiama dall'IP locale). Se HA è dietro un **reverse proxy** e vede anche le richieste locali come «remote» (webhook rifiutato), attiva **«Accetta richieste non locali»** nei Parametri generali. L'**id segreto** nell'URL fa da chiave: tienilo privato.

> Funzione **sperimentale**: quali eventi la tua centrale permette di agganciare a una riga va verificato sul campo.

# Dispositivi disponibili
L'integrazione raggruppa le entità in pochi dispositivi.

## Centrale Inim
Rappresenta la centrale.
- **Sensori:** Zone escluse, Memorie allarme zone, Memorie allarme aree, Scenario attivo.
- **Memoria sabotaggio** (Prime, modalità Native): acceso se una linea o un'area è stata sabotata, anche se il sabotaggio è finito, finché non cancelli le memorie. Gli attributi `zone` e `aree` dicono quali, `zone_in_corso` e `aree_in_corso` quelli ancora in corso. C'è anche per ogni area; mentre il sabotaggio è in corso lo **Stato** dell'area è `tamper`.
- **Diagnostica:** Tensione alimentazione, i sensori di **guasto** (Batteria scarica, Guasto rete, Linea telefonica assente, Disturbo radio, Sabotaggio, Guasto GSM, Guasto Internet, ecc.) e i sensori di **connessione** per modalità di integrazione (**Connessione Native** o **Connessione PrimeLAN**, `connectivity`): accesi quando l'ultimo polling della modalità è andato a buon fine, con l'attributo `ultimo_ok` (aggiornato al massimo una volta al minuto). Hanno anche due attributi a solo scopo diagnostico, `ultima_caduta` e `durata_ultima_caduta` (in secondi): è normale vederli aggiornati spesso, vedi la nota qui sotto.
- **Nota sulle cadute di connessione:** ogni ~71,6 minuti la centrale può riavviare le proprie connessioni di rete per circa 11 secondi, se in quel momento è aperta una connessione. L'integrazione chiude le sue connessioni (Native e, se configurata, PrimeLAN) per circa un secondo attorno a quegli istanti per evitarlo, mantenendo comunque stati e comandi.
- **Registro eventi** (event entity): traccia i log della centrale. Non è in tempo reale (vedi sezione sulla card del registro).
- **Pulsanti:** Annulla esclusioni zone, Cancella memorie aree, e i pulsanti degli **scenari**.
- **Allarme** (`alarm_control_panel`): inserimento/disinserimento guidato dagli scenari (se configurato nelle opzioni).

## Zone
Device unico che contiene tutte le zone. Per ogni zona:
- **Binary sensor** (nome della zona) — stato aperto/chiuso. Consigliato impostarne il tipo con `Mostra come` (Porta, Finestra, Movimento…). L'attributo `zone_id` è il numero della zona.
- Un morsetto a **zona doppia** compare come due zone, ognuna con il proprio nome e la propria esclusione (firmware 4 e 5).
- **Stato** — uno tra `standby` / `alarm` / `tamper` / `short_circuit` / `unknown` (a schermo: Riposo, Allarme, Sabotaggio, Corto, Sconosciuto).
- **Esclusione** (switch) — mostra e cambia lo stato di esclusione/bypass.
- **Memorie allarme** (diagnostica).

## Aree
Device unico con tutte le aree. Per ognuna:
- **Stato inserimento** (select) — `disarmed` / `arm_instant` / `arm_stay` / `arm_away` (a schermo: Disinserito, Istantaneo, Parziale, Totale).
- **Stato** — `ok` / `alarm` / `tamper` (a schermo: Riposo, Allarme, Sabotaggio). L'attributo `partition_id` è il numero dell'area.
- **Cancella memorie** (pulsante).
- **Memorie allarme** (diagnostica).

## Uscite
Device unico con tutte le uscite della centrale, come interruttori (`switch`). Le uscite **dimmerabili** diventano luci (`light`) con regolazione **solo in modalità PrimeLAN**; in Native sono on/off. L'attributo `output_id` è il numero dell'uscita.

## Tapparelle
Device unico con le tapparelle configurate (cover con Apri/Chiudi ed eventuale posizione).

## Termostati
Device unico con i sensori di temperatura dei termostati (solo modalità Native, se presenti sulla centrale).

## Terminali (resistenza in tempo reale)
**Consigliato: 30000 ms.** Prime (modalità Native) e SmartLiving, disattivato di default.

Per attivarlo: *Configura → Intervalli di scansione → "Intervallo lettura resistenze terminali"*.
- `0` = disattivato (default);
- `30000` = consigliato, basta per la diagnostica delle linee;
- minimo `5000`: valori più bassi rallentano la lettura delle zone.

Per ogni terminale cablato (centrale ed espansioni) crea, nel dispositivo **Terminali**:
- un sensore con la **resistenza in kΩ** (lo stesso valore del "Tempo reale" di Prime/STUDIO), con grafico storico. Negli attributi: `stato` (`riposo`, `allarme`, `aperto` per le zone NC, `corto`, `taglio`, `sabotaggio`) ricavato dalle soglie e dal bilanciamento programmati nella centrale, `aperto` al fondo scala e, per le zone doppie, `zona_2` e `stato_zona_2`;
- un sensore diagnostico **Configurazione** con il tipo di bilanciamento, il terminale fisico e le soglie.

Bilanciamenti supportati: tutti quelli di Prime/STUDIO (normalmente aperto, normalmente chiuso, bilanciato, doppio bilanciamento, zona doppia, zona doppia con EOL), con le stesse fasce del "Tempo reale"; per il bilanciato anche con rivelatore *Tapparella* o *Inerziale* (riposo tra la 1ª e la 2ª soglia, l'allarme lo danno gli impulsi). Verificato su Prime120 firmware 4.07: se la memoria della centrale non è quella attesa non viene creato nessun sensore (avviso nel log).

Card singola, se vuoi metterla in una tua plancia (registrata dall'integrazione, nessuna risorsa da aggiungere):
```yaml
type: custom:inim-zone-gauge
entity: sensor.terminali_vol_garage
compact: true        # facoltativo: card bassa, due per colonna
```

## Radio (solo Prime Native)
Se la centrale ha un ricevitore radio **BS200**, per ogni rilevatore radio associato a una zona l'integrazione crea, sul dispositivo **Radio**, due sensori diagnostici:
- **campo radio**: da 0 a 7, lo stesso valore "x/7" del *Monitoraggio radio* di Prime/STUDIO;
- **batteria**: in percentuale.

Negli attributi ci sono il seriale e il modello del rilevatore (UT100, MC300, DT200T…). I valori si leggono ogni 5 minuti, con poche letture brevi. Compaiono da soli, senza opzioni da attivare. Verificato con rilevatori radio sul firmware 5.00; sul 4.07 è verificata la posizione della tabella dei rilevatori, ma non ancora con un rilevatore vero.

Card singola, se vuoi metterla in una tua plancia (registrata dall'integrazione, nessuna risorsa da aggiungere):
```yaml
type: custom:inim-radio-card
field: sensor.radio_poggiolo_est_campo_radio      # obbligatorio: il sensore "campo radio"
battery: sensor.radio_poggiolo_est_batteria       # facoltativo: il sensore "batteria"
name: Poggiolo est                                # facoltativo: di default il nome della zona
```
Mostra segnale (7 barre e Debole / Scarso / Buono / Ottimo) e batteria, colorati in verde, arancione o rosso; l'icona prende il colore del peggiore dei due. Un tocco sulla batteria apre il sensore della batteria, sul resto della card quello del campo radio.

## Pannello Allarme
Nella barra laterale di Home Assistant compare la voce **Allarme**: una pagina unica, fatta apposta per l'allarme, che segue il tema di Home Assistant e funziona su computer, telefono e tablet a parete. Non serve configurarla: legge le entità dell'integrazione (anche se le rinomini). Si può nascondere o rinominare nelle Opzioni → *Parametri generali*.

Le schede sono in alto, come nelle plance di Home Assistant (su telefono solo le icone, con il titolo della scheda sotto). Aprendo la pagina si parte sempre dalla **Dashboard**; la ⚙️ in alto a destra apre le **Impostazioni**.

<img width="900" alt="Pannello Allarme" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-allarme.png" />
<img width="300" alt="Pannello Allarme su telefono" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-mobile.png" />

### Dashboard
- **Stato** grande, con da quanto tempo e chi ha inserito o disinserito (l'utente di Home Assistant, oppure la tastiera o il telecomando dal registro della centrale), modello e firmware della centrale, tensione, scenario attivo e, con PrimeLAN, operatore e segnale GSM.
- **Pulsanti** Fuori casa / In casa / Notte / Vacanza (quelli configurati nel pannello allarme), da **tenere premuti** per confermare; a impianto inserito resta **Disinserisci**. Se il pannello allarme ha un PIN compare il tastierino.
- **Aree** con stato di inserimento e memoria (con *Cancella memoria*).
- **Aree, zone aperte, memorie, zone escluse, guasti**: affiancate due per riga, una card solo per quello che c'è; il resto in una riga verde "nessuna memoria · nessuna esclusione · nessun guasto" (sopra il registro, su schermo largo).
- **Casa**: la [Casa 3D](#casa-3d) del piano scelto, gli altri piani in piccolo accanto (un tocco per cambiare piano) e le telecamere preferite.
- **Preferiti**: uscite, tapparelle, termostati e telecamere scelti con la ⭐ nelle altre schede; con *Riordina* li metti nell'ordine che vuoi.
- **Registro eventi** con icone per tipo e filtro *Tutti / Allarmi* (toccando il titolo si apre il registro completo, che si legge scorrendo e si può limitare a un periodo con **Dal** e **Al**; la centrale conserva gli ultimi 4000 eventi sulle Prime, da 250 a 1000 sulle SmartLiving secondo il modello), e sotto il riepilogo degli **ultimi 7 giorni**. Aree, Casa e registro si possono chiudere: la scelta viene ricordata per ogni utente.

<img width="900" alt="Dashboard completa: aree e zone, la Casa 3D con gli altri piani e le telecamere, preferiti, ultimi 7 giorni accanto al registro" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-dashboard-intera.png" />

### Allarme in corso
Quando scatta l'allarme il pannello diventa rosso a tutto schermo, con la zona che l'ha fatto scattare, la **telecamera dal vivo** di quella zona (con la foto scattata nel momento dell'allarme) e un grande *Disinserisci*. La stessa schermata compare sopra qualsiasi plancia che contiene una card Inim (vedi [Card per le tue plance](#card-per-le-tue-plance)).

<img width="900" alt="Allarme in corso" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-scattato.png" />

### Zone
Tutte le zone, filtri *Aperte / Escluse / Memorie / Recenti*, da quando sono nello stato attuale, pulsante *Escludi / Includi* con conferma dell'invio.

<img width="900" alt="Scheda Zone" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-zone.png" />

### Piantina
Carichi un'immagine per ogni piano (Modifica → *Aggiungi piano*) e trascini le zone e le telecamere al loro posto; le zone si colorano in tempo reale (verde chiusa, rosso aperta, arancione memoria, grigio esclusa). I piani si riordinano con le frecce. Quattro impaginazioni: **un piano**, **uno grande e gli altri piccoli**, **tutti affiancati** e **3D** (piani impilati: tocca un piano per ingrandirlo, pizzica o usa la rotellina per lo zoom).

<img width="900" alt="Piantina" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-piantina.png" />
<img width="900" alt="Piantina 3D" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-piantina-3d.png" />

### Casa 3D
La quinta impaginazione della Piantina: la casa in 3D, che giri e ingrandisci col dito o col mouse (due dita, tasto destro, shift o spazio per spostarla; doppio tocco per centrarla). Le stanze diventano rosse quando una zona è aperta, i rilevatori stanno sui muri con il loro fascio (volumetrico, a tenda o esterno), che si ferma a muri, finestre e porte chiuse.

Con la matita si modifica la casa, piano per piano:
- **Sensori**: li trascini sul 3D, giri e allunghi il fascio, scegli il tipo di fascio e il piano.
- **Muri, porte e finestre**: muri, vetrate e colonne; finestre (normale, verticale senza scuri, piccola in alto), portafinestre, porte, porta blindata, basculante e passaggi; scale a salire o a scendere; terrazze con ringhiera o muretto; pompeiane; recinzioni (rete verde, rete con pali in legno, ferro, staccionata, muretto e ringhiera) con cancelletti e cancelli carrai. Nuovi muri e stanze, stanze rinominabili, *Indietro* per annullare. Accanto, l'anteprima 3D e la legenda dei colori.
- **Aspetto**: colore della facciata, degli scuri, delle porte, della blindata, del basculante, delle scale e della pompeiana; pavimento di ogni stanza e delle terrazze (parquet, piastrelle, cemento).
- **Stanze rosse**: quali zone colorano la loro stanza.

Si parte dalla piantina (*Trasforma in progetto*), importando un progetto **ArchiFacile** o **Sweet Home 3D** (anche senza immagine: dalla scheda Piantina, *Importa progetto* crea un piano per ogni livello) oppure da un foglio bianco (*Disegna da zero*).

<img width="900" alt="Casa 3D" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-casa-3d.png" />
<img width="900" alt="Modifica della Casa 3D: recinzione, anteprima e legenda" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-casa-editor.png" />

### Uscite e tapparelle
Tutte le uscite e le tapparelle. Con la ⭐ scegli quali mostrare anche nella Dashboard; con la **manina** scegli quali si comandano **tenendo premuto** (cancelli, porte: evita i tocchi involontari). Le scelte valgono per tutti i dispositivi e le fanno solo gli amministratori.

Le tapparelle mostrano una finestrella con la posizione stimata e "In chiusura… 60%" mentre si muovono (vedi [Tapparelle](#tapparelle)); toccando la finestrella o il nome si aprono i dettagli.

<img width="900" alt="Scheda Uscite" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-uscite.png" />

### Telecamere
Scegli quali telecamere usare e, con la ⭐, quali mostrare nella Dashboard e nella schermata d'allarme. Per ogni zona puoi indicare **quale telecamera mostrare in caso di allarme**; con *Automatica* usa la più vicina alla zona sulla piantina.

<img width="900" alt="Scheda Telecamere" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-telecamere.png" />

### Timer
I timer della centrale, nel suo ordine, con il badge **Attivo** e l'interruttore per abilitarli. Sul Prime con firmware 4 si modificano anche gli orari: fino a due fasce per giorno, con i pulsanti per copiare un giorno da martedì a venerdì o su tutta la settimana, timer **astronomici** (scostamento in minuti da alba e tramonto) ed **eccezioni** (periodi con orari diversi). *Annulla* ripristina gli orari letti dalla centrale.

<img width="300" alt="Scheda Timer" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-timer.png" />

### Periferiche
Solo Prime Native (firmware 4 e 5; dall'1 al 3 in sola lettura e non ancora provato su una centrale). Le periferiche del bus come nella pagina Periferiche di Prime/STUDIO: **tastiere**, **espansioni**, **lettori**, **moduli domotici**, **sonde di temperatura**, **sirene** (stati di allarme, guasto, IN e LED, verde quando il LED è acceso), **isolatori** (stato, tensione e corrente) e **Nexus** (segnale, credito, rete). Per ognuna firmware e tensione; in rosso quelle con un problema. Si leggono aprendo la scheda e poi ogni minuto (*Aggiorna* per rileggerle subito); con la ⭐ una periferica compare anche nella Dashboard.

### Termostati, Radio, Terminali
**Termostati** con il grafico delle ultime 24 ore, **Radio** (segnale e batteria), **Terminali** (resistenze con le fasce di Prime/STUDIO e l'elenco dei terminali non a riposo).

### Impostazioni (⚙️)
- **Questo dispositivo**: suono quando scatta l'allarme (utile sui tablet a parete).
- **Notifiche** (solo amministratori): per **ogni telefono** con l'app di Home Assistant scegli cosa riceve: *allarme scattato* e *sabotaggio* (notifiche critiche, suonano anche col telefono in silenzioso, con la zona e la foto della telecamera), *allarme inserito*, *allarme disinserito* (con chi l'ha fatto), *guasti*. Toccando la notifica si apre il pannello sulla Dashboard. *Invia una prova* manda una notifica di test.
- **Schede visibili** (solo amministratori): quali schede vede ogni persona.

<img width="900" alt="Impostazioni" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-impostazioni.png" />

Solo gli amministratori di Home Assistant possono cambiare preferiti, pressione lunga, telecamere, notifiche e piantine; gli altri utenti vedono e comandano.

Su un tablet a parete, dopo 2 minuti senza tocchi il pannello torna da solo alla Dashboard. Il pannello è in italiano; con Home Assistant in un'altra lingua è in inglese.

### Card per le tue plance
L'integrazione registra queste card da usare nelle tue plance (nessuna risorsa da aggiungere):

```yaml
type: custom:inim-alarm-card
pin: true          # usa il pannello allarme con PIN (false: quello senza)
compact: true      # piccola, come una card mushroom (facoltativo)
details: false     # senza modello, firmware, tensione, GSM (facoltativo)
blink: false       # non lampeggiare in rosso quando è inserito (facoltativo)
icon_style: filled # compact: soft, filled, white o outline (facoltativo)
```

```yaml
type: custom:inim-output-card
entity: switch.uscite_garage
name: GARAGE                          # facoltativo
icon: mdi:garage                      # facoltativo
compact: true                         # piccola, come una card mushroom (facoltativo)
icon_style: filled                    # compact: soft (cerchio tenue, default), filled (cerchio pieno, icona bianca), white (cerchio bianco, icona colorata) o outline (solo bordo)
color: orange                         # colore dell'icona quando è accesa (facoltativo)
hold: true                            # tenere premuto per comandarla (facoltativo, di default come nella scheda Uscite)
blink: binary_sensor.zone_basculante  # lampeggia in rosso finché questo sensore è aperto (facoltativo)
badge: switch.uscite_carraio_timer    # bollino col timer finché questa entità è accesa (facoltativo)
```

```yaml
type: custom:inim-cover-card
entity: cover.tenda_sala
name: Sala                            # facoltativo
icon_style: filled                    # come sopra (facoltativo)
```

```yaml
type: custom:inim-house-card          # la Casa 3D
floor: Piano terra                    # solo questo piano, per nome o numero (facoltativo: senza, gli altri piani in piccolo accanto)
height: 420                           # altezza in px (facoltativo)
```

La card tapparella mostra la posizione stimata e il movimento ("In chiusura… 60%", con una barra in basso) e ha le frecce su/giù; quando è stretta (mezza colonna) le frecce spariscono e un tocco sull'icona apre o chiude. Toccando il nome si aprono i dettagli.

La card allarme (e il pannello) lampeggia in rosso quando l'impianto è inserito; quella compatta, da disinserita, ha un solo pulsante che apre un popup con le modalità (e il tastierino, se serve il PIN). Le uscite comandate con un tocco aprono i dettagli tenendo premuto.

<img width="600" alt="Card compatte" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/card-compatte.png" />
<img width="700" alt="Stili delle icone: soft, filled, outline" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/card-stili.png" />
<img width="300" alt="Popup della card allarme" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/card-popup.png" />
<img width="600" alt="Card a grandezza piena" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/card-grandi.png" />

## Plancia automatica
L'integrazione può generare da sola la plancia dell'allarme. Non devi scegliere entità né scrivere card: la plancia legge le entità dell'integrazione ogni volta che la apri, quindi resta aggiornata se aggiungi zone o espansioni o se rinomini qualcosa.

### Come crearla
Il modo più semplice: Opzioni → *Parametri generali* → **Mostra anche la plancia automatica nella barra laterale**. Compare la voce *Allarme (plancia)*; per modificarla usa *Prendi il controllo*.

In alternativa, per una plancia tua:
1. *Impostazioni → Plance → **Aggiungi plancia** → **Nuova plancia da zero***, dai un nome (es. "Allarme") e crea.
2. Apri la plancia appena creata e premi la **matita** (Modifica plancia) in alto a destra.
3. Dal menu **⋮** scegli **Editor di configurazione grezza** (in inglese *Raw configuration editor*).
4. Cancella tutto il contenuto e incolla:
   ```yaml
   strategy:
     type: custom:inim-alarm
   ```
5. **Salva** e chiudi l'editor.

> [!NOTE]
> Se compare *"Timeout waiting for strategy element ll-strategy-dashboard-inim-alarm"*, ricarica la pagina del browser (o chiudi e riapri l'app). Succede solo se la pagina era già aperta quando l'integrazione è stata installata o Home Assistant è stato riavviato: il browser non ha ancora caricato la plancia.

### Cosa contiene
La plancia ha fino a cinque viste, che trovi come icone in alto.

#### Vista Allarme (🛡️, sempre presente)

<img width="900" alt="Plancia automatica, vista Allarme" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/plancia-allarme.png" />
| Riquadro | Cosa mostra |
|---|---|
| **Allarme** | Stato della centrale e pulsanti per inserire nelle modalità che supporta (casa, totale, notte…) e disinserire. Se hai attivato il [pannello con PIN](#pannello-allarme-con-pin-facoltativo-per-un-tablet-a-parete), la plancia usa quello e chiede il PIN. Se è installato card-mod, il riquadro lampeggia in rosso quando l'impianto è inserito. |
| **Scenario attivo, Tensione, Zone escluse, Memorie allarme** | I valori principali della centrale a colpo d'occhio. |
| **Riattiva tutte le zone** | Annulla tutte le esclusioni, con richiesta di conferma. |
| **Zone aperte** | Solo le zone aperte in questo momento; il riquadro sparisce quando è tutto chiuso. |
| **Zone** | Tutte le zone: icona rossa e "Aperto" se aperta, "Chiuso" altrimenti ("Sabotaggio" o "Corto" se la centrale li segnala). |
| **Guasti** | I guasti attivi della centrale, oppure "Nessun guasto". |
| **Registro eventi** | Gli ultimi eventi della centrale: ora, evento, chi e come. |
| **Zone escluse** | Le zone escluse, con l'interruttore per riattivarle una per una; altrimenti "Nessuna zona esclusa". |

#### Vista Uscite (🔘, solo se la centrale ha uscite o tapparelle)
- **Uscite**: una tile per ogni uscita, in ordine alfabetico (così "Apri sala 1/2", "Apri sala 1/4"… stanno vicine); un tocco la accende o la spegne.
- **Tapparelle**: una tile per ogni modulo tapparella, con i pulsanti apri / chiudi / stop.

<img width="850" alt="Plancia automatica, vista Uscite" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/plancia-uscite.png" />

#### Vista Radio (📡, solo se ci sono rilevatori radio)

<img width="900" alt="Plancia automatica, vista Radio" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/plancia-radio.png" />
Una card per rilevatore con nome della zona, modello, **segnale** (7 barre, come il "x/7" di Prime/STUDIO) e **batteria**: verde se il valore è buono, arancione se è basso (segnale 3, batteria fino al 40%), rosso se è critico (segnale 0–2, batteria fino al 20%). La stessa card si può usare da sola ([vedi sopra](#radio-solo-prime-native)).

#### Vista Termostati (🌡️, solo se la centrale ha termostati)
- **Temperature**: una tile per ogni termostato con la temperatura attuale.
- **Ultime 24 ore**: il grafico delle temperature di tutti i termostati.

<img width="900" alt="Plancia automatica, vista Termostati" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/plancia-termostati.png" />

#### Vista Terminali (〰️, solo con la lettura delle resistenze attiva)

<img width="900" alt="Plancia automatica, vista Terminali" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/plancia-terminali.png" />
In alto la tabella **Terminali non a riposo**: zona, terminale fisico e stato di ogni linea che non è a riposo (scuri e finestre aperti, volumetrici in allarme, corti, tagli). Se è tutto a posto c'è "✅ Tutti i terminali a riposo".

Sotto, una card per ogni terminale, raggruppate per **Centrale** ed **Espansione 01, 02…** nell'ordine dei morsetti. Ogni card è la barra del "Tempo reale" di Prime/STUDIO:
- la barra è divisa nelle fasce del bilanciamento programmato su quel terminale; le frecce sono le soglie della centrale (1,6 / 5,6 / 9,1 / 12,5 / 18 kΩ di default);
- la linea rossa orizzontale è il valore misurato adesso, ripetuto in grande a destra; "∞" vuol dire linea aperta (fondo scala);
- sotto il valore c'è lo stato; per le zone doppie quello di ciascuna delle due zone.

Colori delle fasce, gli stessi di Prime/STUDIO:
| Colore | Significato |
|---|---|
| 🟩 verde | riposo |
| 🟥 rosso | allarme (nelle zone NC: aperto) |
| 🟧 arancio | allarme della seconda zona (zone doppie) |
| 🟨 giallo | sabotaggio: corto (in basso) o taglio (in alto) |

Un terminale **normalmente chiuso** non ha giallo: con un semplice contatto la centrale non distingue un cavo tagliato da un contatto aperto, quindi sopra la soglia è tutto rosso. Con **doppio bilanciamento** e **zone doppie** il giallo c'è, sopra e sotto.

Se la lettura delle resistenze è disattivata la vista Terminali non compare; se la attivi dopo, compare da sola alla riapertura della plancia.

### Usare solo una vista in una plancia che hai già
Nell'editor di configurazione grezza della tua plancia aggiungi, tra le altre viste:
```yaml
views:
  - strategy:
      type: custom:inim-allarme      # oppure custom:inim-uscite, custom:inim-radio, custom:inim-termostati, custom:inim-terminali
```

### Opzioni (facoltative)
```yaml
strategy:
  type: custom:inim-alarm
  compact: false       # card dei terminali grandi (default: compatte)
  entry_id: 01ABC...   # solo con più centrali: quale usare
```

Per personalizzarla a mano: *⋮ → Prendi il controllo*. La plancia diventa normale e modificabile, ma da quel momento non si aggiorna più da sola.

## Timer
Device unico con i timer della centrale: un binary sensor "attivo" e uno switch "abilitato" per ciascuno (su SmartLiving l'abilitazione è un binary sensor, in sola lettura). Creato **solo se la centrale ha dei timer** (come Termostati, Tapparelle e Uscite).

Sul Prime con firmware 4 gli orari si modificano dalla scheda **Timer** del pannello o con l'azione `inim_alarm.set_timer_schedule`: timer, giorni, fasce `HH:MM-HH:MM` (fino a due), abilitato, tipo (*ordinario* o *astronomico* con gli scostamenti da tramonto e alba) ed eccezioni `gg/mm-gg/mm HH:MM-HH:MM` (fino a 15). Scrive solo i dati indicati e li rilegge dalla centrale.

## GSM
Operatore, Potenza segnale, Credito, Tensione alimentazione. Con il Nexus si leggono anche in Native, senza PrimeLAN, e su SmartLiving 10100.

# Azioni
## Cadute di connessione (`inim_alarm.connection_drops`)
Elenca le cadute di connessione con la centrale registrate nello storico di Home Assistant, dalla più recente. Si lancia da **Strumenti per sviluppatori → Azioni**. Un solo campo, facoltativo: **Giorni** (1-365), quanto indietro guardare. Vuoto: 1 giorno.

```yaml
action: inim_alarm.connection_drops
data:
  days: 2
```

La risposta contiene `dal`, `al`, `totale`, `periodiche` e `altre` e l'elenco `cadute`, ognuna con `inizio`, `periodica` e la durata di ogni connessione caduta (`native_secondi`, `primelan_secondi`). Quando la centrale riavvia la rete cadono insieme Native e PrimeLAN: conta come una sola caduta. Se è caduta una sola delle due connessioni, i totali lo indicano tra parentesi (per esempio `2 (solo Native 1)`). Lo storico copre il periodo conservato dal registratore di Home Assistant (di default 10 giorni).

# Configurazione consigliata
## Rinomina i dispositivi
Rinomina zone e aree con nomi parlanti (funzionano per id, quindi rinominarle è sicuro).
## Disabilita i dispositivi inutilizzati
Puoi disabilitare le entità di zone/aree che non usi.
## Scegli il tipo giusto per i binary sensor delle zone
Per ogni zona apri il binary sensor, icona ingranaggio, e sotto `Mostra come` scegli Porta, Finestra, Movimento, ecc.

## Card del registro eventi (senza card personalizzate)
La card **Markdown** integrata può mostrare il registro come tabella leggendo l'attributo `events` dell'entità evento. Crea una card Markdown e incolla:
```yaml
type: markdown
title: Registro centrale
entity_id:
  - event.inim_alarm_panel_log_events
content: >
  | Ora | Evento | Chi | Come |

  |---|---|---|---|

  {% for e in state_attr('event.inim_alarm_panel_log_events', 'events') or [] -%}

  | {{ as_timestamp(e.timestamp) | timestamp_custom('%d/%m %H:%M:%S') }} | {{ e.type }} | {{ e.location or '' }} | {{ e.agent or '' }} |

  {% endfor %}
```
Sostituisci `event.inim_alarm_panel_log_events` con l'id dell'entità evento della tua centrale. L'attributo `events` contiene gli ultimi eventi, ciascuno con `timestamp`, `type`, `location` e `agent`; adatta colonne e formato data a piacere. Per la larghezza intera usa una vista di tipo **Pannello**.

### Registro in un box con scroll (card-mod)
Il registro può diventare lungo e "spaginare" la vista. Per racchiuderlo in un **box ad altezza fissa con scroll interno** (titolo fermo, tabella che scorre) usa [card-mod](https://github.com/thomasloven/lovelace-card-mod) (installabile da HACS). Stessa card Markdown di sopra, con `grid_options` e `card_mod` aggiunti:
```yaml
type: markdown
title: Registro centrale
entity_id:
  - event.inim_alarm_panel_log_events
content: >
  | Ora | Evento | Chi | Come |

  |---|---|---|---|

  {% for e in state_attr('event.inim_alarm_panel_log_events', 'events') or [] -%}

  | {{ as_timestamp(e.timestamp) | timestamp_custom('%d/%m %H:%M:%S') }} | {{ e.type }} | {{ e.location or '' }} | {{ e.agent or '' }} |

  {% endfor %}
grid_options:
  columns: full
  rows: 8
card_mod:
  style: |
    ha-card {
      height: 100%;
      display: flex;
      flex-direction: column;
    }
    ha-card .card-content {
      overflow-y: auto;
    }
```
`rows` fissa l'altezza del box (in una vista a sezioni, 1 riga ≈ 56px: 8 righe ≈ una card media); l'`overflow-y: auto` sul contenuto fa scorrere la tabella senza spostare il resto. Aumenta o diminuisci `rows` per cambiare l'altezza.

# Configurazione della centrale Inim Prime
## Requisiti
- Per la modalità **PrimeLAN** serve una centrale Inim Prime con la **scheda di rete PrimeLAN**: senza quella scheda PrimeLAN non è utilizzabile (puoi acquistarla e installarla da solo o tramite un installatore). Il manuale della scheda è qui: [manuale Inim PrimeLAN](https://www.manualslib.com/manual/3494645/Inim-Primelan.html?page=4#manual).
- Per la modalità **Native** serve la raggiungibilità della porta del protocollo locale della centrale (TCP, default **6004**) e la password del protocollo.

In entrambi i casi si configura la centrale con il software **Prime/STUDIO** su Windows (download: [Inim Prime/STUDIO](https://archive.org/details/primestudio_4002_setup)).

## Prepara la centrale
### Connessione alla centrale
Apri Prime/STUDIO e clicca su `Open panel connected`, poi seleziona `Prime LAN`:

<img width="905" alt="img01" src="https://github.com/user-attachments/assets/9507ebab-88d9-46d6-84a3-f51cedd98854" />

Inserisci IP e password della centrale e clicca `Next`.
Verificata la comunicazione, vedrai la centrale rilevata, la versione firmware e il **numero di serie**.
È **FORTEMENTE CONSIGLIATO** copiare correttamente il numero di serie e conservarlo: servirà dopo nella configurazione di Home Assistant.
Poi clicca `Open the panel`.

### Fai un backup della configurazione
La prima cosa da fare, se non l'hai già fatto, è copiare la configurazione della centrale.
Scarica la configurazione attuale cliccando sull'icona `Download` in alto a sinistra:

<img width="634" alt="img02" src="https://github.com/user-attachments/assets/14a5bdee-61f4-4811-a8a0-f3a0932b18a2" />

Al termine clicca `Save`, scegli un nome e `OK`.
In caso di problemi potrai ripristinare aprendo (`Open`) la configurazione salvata e premendo l'icona `Upload`.

### Controlla le impostazioni di rete
Dopo il backup, clicca `Control panel parameters` nel pannello di sinistra:

<img width="265" alt="img03" src="https://github.com/user-attachments/assets/6f3d5703-8dd9-416a-8562-cd8c72a93674" />

Poi `IP connection parameters`:

<img width="693" alt="img04" src="https://github.com/user-attachments/assets/283bb9bc-3dec-4172-b275-bf16d8bb2944" />

Controlla se è attivo `Obtain an IP address automatically`.
Se è attivo, la centrale usa parametri ottenuti dal DHCP: in Home Assistant serve un IP statico (o almeno un hostname). Se vuoi tenere il DHCP, riserva un IP statico per la centrale sul tuo server DHCP (di solito il router). Se preferisci disabilitare il DHCP, imposta i parametri e annota l'indirizzo IP, che userai nella configurazione dell'integrazione.
Dopo le modifiche, carica la configurazione aggiornata con `Upload`:

<img width="557" alt="img05" src="https://github.com/user-attachments/assets/cbf3c2b3-b2b0-44d0-8ddf-d0ca6fd3612c" />

### Aggiorna il firmware
Consigliato aggiornare il firmware della centrale, cliccando qui (in alto a destra):

<img width="112" alt="img06" src="https://github.com/user-attachments/assets/79168438-cfd7-42e8-93f4-d3dfaf3d19d9" />

### Configura PrimeLAN (solo per la modalità PrimeLAN)
A centrale aggiornata, clicca `PrimeLAN settings` nel pannello di sinistra:

<img width="298" alt="img07" src="https://github.com/user-attachments/assets/1d949b2c-cdca-49a8-b6c6-d9b8feb2ed98" />

Prima di operare, carica la configurazione attuale con l'icona di download in alto a sinistra (può volerci un po'), poi clicca `Web API` in alto a destra:

<img width="915" alt="img09" src="https://github.com/user-attachments/assets/c6742134-35d5-4fe2-b3bb-e82b51f3140d" />

Attiva `API HTTP/HTTPS enable`, poi `Generates` per creare una nuova API Key.
La API Key ti servirà nella configurazione di Home Assistant. Dà accesso a gran parte delle funzioni della centrale: se pensi sia compromessa, rigenerala (ricordandoti di ricaricare la configurazione dopo).
Seleziona quale `Code` userà la Web API per le operazioni. Consigliato creare un codice dedicato solo a questo scopo.
Attiva `Only Allow connections via HTTPS`: così la API Key non viaggia in chiaro sulla rete (il protocollo è datato, ma su LAN va bene). In Home Assistant lascia poi spuntato `Usa HTTPS` nella sezione PrimeLAN.
L'opzione `Not allow disalarm` è a tua scelta: se attiva, alcune operazioni falliranno e al momento l'integrazione non supporta bene questo caso.
Al termine clicca `Upload` per caricare la nuova configurazione.

# Crediti
Questo progetto nasce dal lavoro di [Pitscheider](https://github.com/Pitscheider) (GPL-3.0), autore della libreria di comunicazione originale con la centrale Prime.

# Marchi
INIM e Inim Prime sono marchi o marchi registrati di INIM Electronics S.r.l.
Questo progetto **non è affiliato, approvato o supportato da INIM Electronics S.r.l.**

# Licenza
Questo progetto è rilasciato sotto **GNU General Public License v3.0 (GPL-3.0)**.
Sei libero di usarlo, modificarlo e ridistribuirlo nei termini della licenza GPL-3.0. Vedi il file `LICENSE` per i dettagli.
