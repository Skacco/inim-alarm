## Novità 2.1.0

- registro eventi completo, con scorrimento e filtro per data
- sabotaggio di aree e zone (Prime): in corso, in memoria e notifica dedicata
- pannello separato nella barra laterale per ogni centrale (opzione)
- con più centrali il pannello si riapre sull'ultima scelta
- fix notifiche con più centrali
- fix ordine degli eventi su SmartLiving
- caduta di connessione singola segnalata come avviso, non più come errore

## Novità 2.0.1

- orario nelle notifiche di allarme
- fix pannello sotto la barra di stato del telefono
- fix timer inesistenti su Prime 60 e 120
- supporto Prime con firmware 1.x, 2.x e 3.x: periferiche, temperature e timer (sola lettura, da verificare)
- fix Nexus, tastiere e periferiche su SmartLiving con SmartLAN/SI
- fix falso guasto Internet su SmartLiving

## Novità 2.0.0

**L'integrazione ora si chiama Inim Alarm.** Il repository è diventato `Skacco/inim-alarm` (il vecchio indirizzo funziona ancora) e il dominio è `inim_alarm`, prima `inim_prime`. Il nome nuovo vale per tutte le centrali, Prime e SmartLiving.

### Pannello Allarme
- nuova voce **Allarme** nella barra laterale: dashboard, zone, piantina, uscite, termostati, timer, centrale, periferiche, terminali, telecamere
- allarme in corso a tutto schermo, con zona, telecamera e foto
- piantine 2D e **Casa 3D** (anche da ArchiFacile e Sweet Home 3D)
- notifiche sul telefono: allarme, inserimento, disinserimento, guasti
- walk test e cronologia delle zone
- nuove card per le plance: allarme, uscite, tapparelle, casa
- schede visibili per persona, pannello solo per amministratori
- backup ZIP e fotografia TXT della programmazione

### Prime
- programmazione in lettura: aree, zone, uscite, scenari, tastiere, lettori, sirene, rubrica, codici (senza PIN), chiavi, eventi programmabili
- timer: orari, eccezioni e timer astronomici modificabili, anche su firmware 5
- periferiche: firmware, tensione, stato e morsetti collegati
- moduli domotici, sirene in tempo reale, Nexus e comandi SMS
- opzione «Utente per le uscite»
- webhook in tempo reale anche in Native
- avvio di Home Assistant più veloce
- fix comandi e scenari con PrimeLAN 4.00
- fix registro e funzioni di codici e chiavi

### SmartLiving
- SmartLAN/G e SmartLAN/SI (anche con criptazione)
- 505, 515, 1050 e 10100, firmware dall'1.0 al 6.x
- timer: attivazione, orari ed eccezioni modificabili
- termostati: modo, stagione, temperatura e programmi modificabili
- programmazione in lettura come sulla Prime; codici e chiavi solo in lettura
- resistenza (kΩ), stato, bilanciamento e soglie delle linee
- zone doppie, radio, periferiche, stato centrale e batteria
- registro eventi con i nomi giusti per ogni firmware
- provate su centrali vere: 1050 (5.11, 6.x) e 10100 (6.07); le altre e la modifica dei timer non ancora

### Attenzione
- ogni centrale usa **o Native o PrimeLAN**, non più insieme: chi le aveva entrambe resta in Native

### Cosa fare per aggiornare

Riguarda solo chi ha già l'integrazione installata sotto il vecchio dominio `inim_prime`. Il Marketplace non aggiorna un'integrazione che cambia dominio: mostra «changed its domain… uninstall it and install it again». Ci sono due strade.

**Modo semplice: riparti da zero.** Riconfiguri la centrale a mano (perdi opzioni, piantine, preferiti e le automazioni basate sul dispositivo; le automazioni e le plance basate sulle entità restano, se elimini la vecchia integrazione **prima** di aggiungere la nuova).

1. In `Impostazioni` → `Dispositivi e servizi` elimina la vecchia integrazione. Se chiede «Elimina e disinstalla?», qui va bene.
2. Nel Marketplace apri **Inim Alarm**, menu ⋮ → **Disinstalla**, poi **Installa** la 2.0 e riavvia.
3. `Aggiungi integrazione`, cerca `Inim Alarm` e riconfigura la centrale.

**Per non perdere la configurazione: dal terminale.** Mantiene opzioni, piantine, preferiti ed entità (stessi entity_id: storico, plance e automazioni restano). **Non usare** *Disinstalla* né *Elimina e disinstalla* finché le centrali sono configurate.

1. Nel terminale (app Terminal & SSH) installa la 2.0 accanto alla vecchia:
   ```
   wget -O /tmp/inim_alarm.zip https://github.com/Skacco/inim-alarm/releases/download/2.0.1/inim_alarm.zip && mkdir -p /config/custom_components/inim_alarm && unzip -o /tmp/inim_alarm.zip -d /config/custom_components/inim_alarm
   ```
2. In `Impostazioni` → `Dispositivi e servizi` apri la vecchia integrazione, menu ⋮ della centrale → **Disattiva** (non eliminarla), poi riavvia Home Assistant. Se resta attiva, al passo 3 esce «Invalid handler specified».
3. `Aggiungi integrazione`, cerca `Inim Alarm` e scegli **Sposta le centrali dalla versione precedente**. Vengono spostati configurazione, opzioni, dispositivi, entità, piantine, Casa 3D, preferiti, colori e la plancia della barra laterale.
4. Ora la vecchia non ha più centrali: nel Marketplace **Disinstalla** (cancella `custom_components/inim_prime`), poi **Installa** la 2.0 e riavvia.

### Da cambiare a mano

- Le automazioni e gli script che chiamano i servizi `inim_prime.*`: diventano `inim_alarm.*`.
- L'evento `inim_prime_alarm_command_result`: diventa `inim_alarm_alarm_command_result`.
- Le plance fatte a mano con `strategy: custom:inim-prime`: diventa `custom:inim-alarm`.
- I link salvati, per esempio sul tablet a parete: il pannello `/inim-prime-pannello` diventa `/inim-alarm` e la plancia `/inim-prime` diventa `/inim-alarm-plancia`.

Le card (`inim-alarm-card`, `inim-zone-gauge`, ecc.) non cambiano.

## Novità 1.6.0

- **Pannello Allarme**: nuova voce **Allarme** nella barra laterale, una pagina fatta apposta per l'allarme che segue il tema di Home Assistant e va bene su computer, telefono e tablet a parete. Schede **Dashboard**, **Zone**, **Piantina**, **Uscite**, **Termostati**, **Timer**, **Periferiche**, **Telecamere**, **Radio**, **Terminali** e **Impostazioni**. Si nasconde o si rinomina in *Parametri generali*. [Dettagli nel README](https://github.com/Skacco/inim-prime/blob/1.6.0b16/README.md#pannello-allarme).
- **Dashboard**: stato con chi ha inserito e da quanto, pulsanti da tenere premuti (con tastierino se c'è il PIN), aree, zone aperte (quelle escluse in grigio), memorie, esclusioni e guasti in riquadri che si chiudono, la Casa 3D con le telecamere, i preferiti con la ⭐ (uscite, tapparelle, termostati, telecamere, rilevatori radio, terminali, periferiche, stato della centrale, batteria e alimentatore) da riordinare, il registro eventi e gli ultimi 7 giorni.
- **Timer** (Prime): gli orari programmati si leggono e si modificano dalla scheda **Timer**: fasce per giorno, timer astronomici (scostamento da alba e tramonto) ed eccezioni, con i pulsanti per copiare un giorno da martedì a venerdì o su tutta la settimana. I timer sono nell'ordine della centrale.
- **Periferiche** (Prime Native, firmware 4 e 5): nuova scheda con tastiere, espansioni, lettori, moduli domotici, sonde di temperatura, sirene, isolatori e Nexus, con firmware, tensione e stato come in Prime/STUDIO. Le sirene mostrano gli stati IN e LED, gli isolatori la corrente. Ogni periferica si può mettere in Dashboard con la ⭐.
- **Moduli domotici** (Prime, firmware 4): nella scheda Periferiche funzione (avvolgibile, luce, generica), tipologia di funzionamento e, per le tapparelle, tempi di salita, discesa e aggiuntivo.
- **Nexus** (Prime): segnale, credito, rete e tensione letti anche in Native, senza PrimeLAN. Nella sua scheda anche l'elenco dei **comandi SMS** programmati, con lo scenario o l'uscita che attivano.
- **Utente per le uscite** (nuova opzione, Prime Native): mostra solo le uscite che un utente della centrale può comandare, come fa PrimeLAN con il suo utente. Senza utente né PrimeLAN vengono nascoste le uscite che hanno ancora il nome predefinito della centrale.
- **SmartLiving SmartLAN/G**: ora si collegano anche le schede **SmartLAN/G**, non solo le /SI. In configurazione scegli il tipo di scheda; per la /G servono **nome utente** e **password** (il collegamento è cifrato).
- **SmartLiving 10100**: corretti gli indirizzi di nomi, zone, aree e scenari. Nuove **zone doppie** (es. MC200 contatto + inerziale), con stato, esclusione e memoria; *Includi tutte* comprende anche quelle. In più **timer**, **termostati**, **dispositivi radio** (campo e batteria) e **Nexus**.
- **SmartLiving firmware 5.11** (1050): nomi di aree, zone e scenari letti correttamente; compaiono solo le zone con un nome. Esclusione delle zone, aree delle zone e registro eventi non sono ancora disponibili su questo firmware.
- **SmartLAN/SI con criptazione**: nuova casella *Criptazione dati* nel modulo della SmartLAN/SI, per le schede su cui è attiva in SmartLeague.
- **Allarme in corso**: schermata rossa a tutto schermo con la zona, la telecamera dal vivo e la foto scattata nel momento dell'allarme; compare anche sopra le plance con una card Inim.
- **Piantina**: un'immagine per piano con zone e telecamere colorate in tempo reale; impaginazioni un piano, uno grande e gli altri piccoli, tutti affiancati, piani impilati in 3D e **Casa 3D**.
- **Casa 3D**: la casa in 3D, da girare e ingrandire, con le stanze che diventano rosse e i rilevatori con il loro fascio. Si modifica piano per piano: muri, finestre e porte di vari tipi, basculante, scale, terrazze, pompeiane, recinzioni con cancelli, colori e pavimenti. Si parte dalla piantina, da un progetto **ArchiFacile** o **Sweet Home 3D** (un piano per ogni livello, senza bisogno di immagini) o da un foglio bianco su cui disegnarla. [Dettagli nel README](https://github.com/Skacco/inim-prime/blob/1.6.0b16/README.md#casa-3d).
- **Dispositivi**: i modelli non contengono più "Prime" (es. *Inim Zone*, *Inim Aree*), così sono corretti anche per le SmartLiving.
- **Debug**: le azioni di lettura della memoria aspettano la fine delle pause della connessione e si ricollegano da sole.
- **Notifiche** per ogni telefono con l'app di Home Assistant: allarme scattato (notifica critica con zona e foto), inserito, disinserito con chi l'ha fatto, guasti e sabotaggi.
- **Nuove card** per le plance: `inim-alarm-card`, `inim-output-card`, `inim-cover-card` e `inim-house-card` (la Casa 3D), anche in versione compatta. [Esempi nel README](https://github.com/Skacco/inim-prime/blob/1.6.0b16/README.md#card-per-le-tue-plance).

È una beta (1.6.0b16): per installarla in HACS attiva *Mostra versioni beta* nell'integrazione.

### Da sapere prima di aggiornare dalla 1.6.0b10 o precedenti

- **Native o PrimeLAN, non più insieme.** Ogni centrale usa una sola modalità di integrazione.
  - Se avevi Native + PrimeLAN, dopo l'aggiornamento resta il **Native**.
  - I dati della PrimeLAN restano salvati e in **Riparazioni** compare un avviso.
  - Per passare alla PrimeLAN: *Riconfigura* → *Solo PrimeLAN*, con i campi già compilati.
- Con il Native spariscono:
  - il sensore *Connessione PrimeLAN*;
  - il push in tempo reale;
  - l'opzione *Mostra uscite non disponibili via PrimeLAN*.

  Operatore, segnale e credito si leggono comunque dal Nexus.
- **Uscite:** senza il filtro della PrimeLAN possono comparire uscite in più. Per vedere solo quelle di un utente usa *Utente per le uscite*.
- Il pannello allarme resta la stessa entità: automazioni e plance non cambiano.

### Novità della 1.6.0b16

- **Zone**: nuova colonna **Cronologia** a destra con aperture e chiusure delle ultime 24 ore, divise per giorno, con le aree della zona tra quadre.
- **Walk test** (scheda Zone): si aprono le zone una alla volta e compaiono in ordine con l'ora; sotto restano quelle mancanti. Resta attivo anche nelle altre schede (sulla scheda Zone il conteggio, es. 5/43) finché premi *Termina* o per 30 minuti non si apre nessuna zona; poi il riepilogo da copiare. Non invia niente alla centrale.

### Novità della 1.6.0b14

- **Password rifiutata**: non scatta più per sbaglio quando la rete torna dopo un'interruzione (switch spento, router riavviato). L'integrazione si ferma solo dopo tre connessioni di fila chiuse dalla centrale senza risposta, a circa un minuto l'una dall'altra.
- **Dashboard**: la sezione *Casa* compare anche con la sola piantina 2D: il piano scelto in grande, gli altri in piccolo accanto. I piani disegnati in 3D restano in 3D.

### Novità della 1.6.0b13

- **Dashboard**: tornano le barre di *Ultimi 7 giorni*, sparite con la b11.
- **Periferiche**: su firmware 5 le zone doppie e quelle sulle tastiere vanno al morsetto giusto.
- **Firmware 5**: le aree di ogni zona ora si leggono giuste, e con loro gli anelli colorati e il filtro per area della piantina.
- Richiede **inim-prime-native 0.3.6**.

### Novità della 1.6.0b12

- **Terminali**: raggruppati per dispositivo (centrale, tastiere, espansioni, moduli domotici) in ordine di morsetto; ogni gruppo si chiude toccando il titolo.
- **Periferiche**: in ogni scheda gli indicatori *Sabotaggio* e *Scomparsa*. I nomi dei morsetti stanno su una riga; "riposo" e "non in HA" li dice l'icona.

### Novità della 1.6.0b11

- **Periferiche**: i morsetti di centrale, espansioni, tastiere e moduli domotici con la zona o l'uscita collegata, come in Prime/STUDIO. Sirene, isolatori, Nexus, lettori e sonde affiancati.
- **Zone e uscite**: nuovo attributo `posizione` (es. *Espansione 02 T03*).
- **Zone**: il "da quando" resta dopo un riavvio di Home Assistant (nuovo attributo `ultimo_cambio`).
- **Piantina**: un anello col colore dell'area intorno a ogni zona e una legenda che filtra per area. I fasci dei volumetrici anche in 2D, fermati dai muri.
- **Centrale**: pulsante *Aggiorna*, avviso se la centrale non risponde, nuovi controlli *Batteria non presente*, *Batteria inefficiente* e *Sabotaggio Nexus*.
- **Pannello**: le letture fallite riprovano da sole; le telecamere non lampeggiano più.
- Richiede **inim-prime-native 0.3.5**.

### Novità della 1.6.0b10

- **Sospendi collegamento**: nelle Impostazioni del pannello c'è un pulsante rosso, e in più un interruttore e una durata come entità. Servono a fermare letture e comandi verso la centrale mentre la programmi o la aggiorni. Il collegamento riprende da solo dopo il tempo scelto, da 15 minuti a 8 ore. Funziona con Prime (Native e PrimeLAN) e con SmartLiving.
- **Icone** (Prime Native): nuova scheda per vedere e disegnare le 80 icone della centrale. Ogni icona mostra chi la usa, cioè scenari, uscite (ON)/(OFF) e scorciatoie delle tastiere, con i loro nomi.
- **Termostati** (Prime): ora sono entità clima, con l'editor del programma orario.
- **Tapparelle** (moduli Smart): si comandano direttamente, con la posizione reale letta dal modulo.
- **Periferiche**: nuovo dispositivo **Periferiche** con alcune entità di riepilogo:
  - periferica manomessa;
  - periferica scollegata;
  - tensione minima;
  - numero di periferiche.

  Tensione, tamper e scomparsa di ogni singola periferica sono nello stesso dispositivo, disabilitati di default. Tamper e scomparsa sono verificati su firmware 5.
- **Alimentatore**: tensioni, correnti e temperature si aggiornano insieme allo stato della centrale, ogni 10 secondi di default. Prima era ogni 5 minuti. Quando apri la scheda **Centrale** si leggono subito. Il parametro si chiama ora *Intervallo scansione stato centrale e alimentazione*.
- **Pannello**:
  - al posto di "unavailable" compare il motivo (collegamento sospeso, centrale in programmazione, non raggiungibile);
  - gli errori di lettura sono spiegati in modo semplice e la lettura riprova da sola;
  - il salvaschermo si può spegnere;
  - le icone delle zone sono più semplici;
  - le notifiche si silenziano per un tempo a scelta;
  - le impostazioni sono su due colonne.
- **Allarme**: il suono nel browser si ferma subito al disinserimento, anche senza ricaricare la pagina.
- Richiede **inim-prime-native 0.3.4**.

### Novità della 1.5.10

- **SmartLiving**: se la centrale non si collega, il motivo viene scritto nel log; il debug ora mostra anche il dialogo con la scheda.
- **Debug**: un solo interruttore ("Abilita registrazione di debug") per l'integrazione e tutte le librerie, Native, PrimeLAN e SmartLiving.
- **Alimentatore**: i sensori non spariscono più se la prima lettura dopo un riavvio fallisce.

### Novità della 1.5.9

- **PrimeLAN**: corretta la connessione Native con alcune schede PrimeLAN (es. firmware 4.00), che davano *"Inner frame length mismatch"*.

### Novità della 1.5.8

- **PrimeLAN 4.00**: connessione Native anche con le schede che dichiarano una lunghezza sbagliata nelle risposte.
- Il debug dell'integrazione mostra anche il log della libreria Native.

### Novità della 1.5.7

- **Zone doppie**: la memoria allarme ora si aggiorna correttamente.
- Stato inserimento delle aree: **Disinserito** al posto di *Disinserita*.

### Novità della 1.5.6

- **Alimentatore**: temperature, tensioni e correnti della pagina Power di Prime/STUDIO (uscite, AUX, bus, carica e scarica della batteria), lette ogni 5 minuti.

### Novità della 1.5.5

- **Centrale**: nuovi sensori per sabotaggi, ponticello di servizio, programmazione e batteria (tensione, temperatura, resistenza).
- Azione di debug **Leggi stato**.

### Novità della 1.5.4

- **Radio**: batteria e segnale dei dispositivi BS200 anche quando il ricevitore non è il primo. Riconosciuti MC100 e UT100S.

### Novità della 1.5.3

- **Termostati e radio**: niente più errori se la centrale chiude la connessione per pochi secondi.

### Novità della 1.5.2

- **Terminali**: stato corretto per i terminali **bilanciati con rivelatore Tapparella o Inerziale**; il sensore Configurazione indica anche il tipo di rivelatore.

### Novità della 1.5.1

- **Terminali**: ora hanno uno stato anche i terminali **normalmente aperti** e **bilanciati** (singolo bilanciamento), con le fasce di Prime/STUDIO; con il firmware 5 i terminali della centrale si leggono correttamente.
- **Plancia automatica**: niente più errore *"Timeout waiting for strategy element"* se la pagina era aperta durante il riavvio (le card sono registrate come risorsa di Lovelace).

### Novità della 1.5.0

- **Radio** (Native): per ogni rilevatore radio dei ricevitori BS200, **campo radio** (0–7, come in Prime/STUDIO) e **batteria** in %, sul nuovo dispositivo **Radio**. Compaiono da soli se ci sono rilevatori.
- **Plancia automatica**: nuove viste **Uscite** (uscite in ordine alfabetico e tapparelle), **Radio** (una card per rilevatore con segnale e batteria) e **Termostati** (temperature e grafico 24 ore), visibili solo se servono.
- **Firmware 5**: ora funzionano anche la lettura dei terminali (kΩ) e le uscite dedicate della scheda (relè, Uscita 1, Uscita 2…).
- **Card `inim-radio-card`**: segnale (7 barre) e batteria di un rilevatore radio, colorati in verde, arancione o rosso, con icona per modello; da usare anche nelle proprie plance. [Esempio nel README](https://github.com/Skacco/inim-prime#radio-solo-prime-native).

## Novità 1.4.0

- **Plancia automatica**: con la strategia `custom:inim-prime` Home Assistant crea da solo la plancia dell'allarme (pannello, zone, guasti, registro eventi) e la tiene aggiornata. [Istruzioni nel README](https://github.com/Skacco/inim-prime#plancia-automatica).
- **Terminali** (Native): resistenza di ogni terminale cablato in tempo reale, come il "Tempo reale" di Prime/STUDIO, con lo stato della linea ricavato da soglie e bilanciamento. Si attiva dalle opzioni (consigliato 30000 ms).
- **Card `inim-zone-gauge`**: la barra colorata di Prime/STUDIO per un terminale, da usare anche nelle proprie plance.

## Novità 1.3.0 – 1.3.2

- Supporto alle centrali **Inim SmartLiving** (SmartLAN); nuovo nome "Inim Prime & SmartLiving".
- Prime Native: scenari, registro eventi, guasti e tensione; pannello allarme a scenari anche senza PrimeLAN.
- Correzioni sullo scenario attivo e sulla diagnostica.

## Novità 1.2.0 – 1.2.2

- Connessione Native stabile anche durante il riavvio periodico della rete della centrale (ogni ~72 minuti).
- Avviso in Riparazioni se la password Native viene rifiutata; azione «Cadute di connessione»; controllo della porta esposta su Internet.
- Diagnostica scaricabile senza dati sensibili; azioni di debug solo in lettura e solo per amministratori.

## Novità 1.1.0 – 1.1.7

- Pannello allarme ad aree, a scenari o misto, con attivazione di uscite e pannello aggiuntivo con PIN per tablet.
- Opzioni ridisegnate in sezioni con un unico «Salva ed esci»; avvio molto più rapido.
- Connessione più stabile: stato mantenuto per brevi cadute, riconnessione rapida, comandi in coda.
- Push in tempo reale via webhook (zone, uscite, aree); zone doppie corrette con firmware 4 e 5.

---
⭐ Se l'integrazione ti è utile, lascia una stella al [repository](https://github.com/Skacco/inim-prime): aiuta altri a trovarla.
