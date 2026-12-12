## Novità 1.6.0

- **Pannello Allarme**: nuova voce **Allarme** nella barra laterale, una pagina fatta apposta per l'allarme che segue il tema di Home Assistant e va bene su computer, telefono e tablet a parete. Schede **Dashboard**, **Zone**, **Piantina**, **Uscite**, **Termostati**, **Telecamere**, **Radio**, **Terminali** e **Impostazioni**. Si nasconde o si rinomina in *Parametri generali*. [Dettagli nel README](https://github.com/Skacco/inim-prime/blob/1.6.0b4/README.md#pannello-allarme).
- **Dashboard**: stato con chi ha inserito e da quanto, pulsanti da tenere premuti (con tastierino se c'è il PIN), aree, zone aperte (quelle escluse in grigio), memorie, esclusioni e guasti in riquadri che si chiudono, la Casa 3D con le telecamere, i preferiti con la ⭐ (uscite, tapparelle, termostati, telecamere, rilevatori radio, terminali, stato della centrale, batteria e alimentatore) da riordinare, il registro eventi e gli ultimi 7 giorni.
- **SmartLiving SmartLAN/G**: ora si collegano anche le schede **SmartLAN/G**, non solo le /SI. In configurazione scegli il tipo di scheda; per la /G servono **nome utente** e **password** (il collegamento è cifrato).
- **SmartLiving non ancora verificate**: se la configurazione non si legge, l'integrazione si collega lo stesso con le sole aree, e i servizi di debug della memoria funzionano anche sulle SmartLiving.
- **Allarme in corso**: schermata rossa a tutto schermo con la zona, la telecamera dal vivo e la foto scattata nel momento dell'allarme; compare anche sopra le plance con una card Inim.
- **Piantina**: un'immagine per piano con zone e telecamere colorate in tempo reale; impaginazioni un piano, uno grande e gli altri piccoli, tutti affiancati, piani impilati in 3D e **Casa 3D**.
- **Casa 3D**: la casa in 3D, da girare e ingrandire, con le stanze che diventano rosse e i rilevatori con il loro fascio. Si modifica piano per piano: muri, finestre e porte di vari tipi, basculante, scale, terrazze, pompeiane, recinzioni con cancelli, colori e pavimenti. Si parte dalla piantina, da un progetto **ArchiFacile** o **Sweet Home 3D** (un piano per ogni livello, senza bisogno di immagini) o da un foglio bianco su cui disegnarla. [Dettagli nel README](https://github.com/Skacco/inim-prime/blob/1.6.0b4/README.md#casa-3d).
- **Notifiche** per ogni telefono con l'app di Home Assistant: allarme scattato (notifica critica con zona e foto), inserito, disinserito con chi l'ha fatto, guasti e sabotaggi.
- **Nuove card** per le plance: `inim-alarm-card`, `inim-output-card`, `inim-cover-card` e `inim-house-card` (la Casa 3D), anche in versione compatta. [Esempi nel README](https://github.com/Skacco/inim-prime/blob/1.6.0b4/README.md#card-per-le-tue-plance).

È una beta (1.6.0b4): per installarla in HACS attiva *Mostra versioni beta* nell'integrazione.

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
