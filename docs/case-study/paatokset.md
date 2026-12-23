# Päätökset

**O** = omistaja, **C** = Claude. "Seuraus" kertoo, mitä päätöksestä opittiin.

## Suunta

| Päätös | Ehdotti | Päätti | Seuraus |
|---|---|---|---|
| Ei rakenneta mitään ennen kuin idea kestää | O | O | Puolitoista tuntia ideointia, monta hylättyä ideaa, ei turhaa koodia |
| Rocket Leaguesta Deadlockiin | O kysyi, C suositteli | O | Avoin data ottelun jokaisesta sekunnista |
| Ei tarvitse olla myytävä tuote, vaan jotain mitä joku oikeasti käyttää | O | O | Ohjasi valintoja loppuun asti |
| Ratkaisevaa hetkeä ei pysäytetä kesken lähetyksen | O | O | C:n haamuidea muuttui pelin jälkeiseksi |
| Puhetta kuunteleva agentti hylätään | C ehdotti, O epäili tarkkuutta ja hintaa | C perui | Nimet tunnistuivat väärin, joten idean ydin oli heikko |
| Hackathon pysyy raamina | O | O | C oli jo unohtamassa sen isomman idean takia |
| Koodin saa tehdä tekoälyllä, myös animaation koodin | O | O | C jarrutti kahdesti tulkitsemalla sääntöjä varovaisemmin |
| **Hackathon sivuun, yleisöksi pelaajat itse** | **O** | **O** | Projektin tärkein päätös |
| Kysymykset oikeilta kavereilta | O | O | "Rage-midboss" muuttui mitattavaksi kysymykseksi |
| Yksityisiä pelejä ei haeta kiertotietä | C | C | Kaveri vaihtoi itse profiilinsa julkiseksi |
| Sama sivu kenelle tahansa pelkällä ID:llä | O | O | Laskenta ja näyttö erotettiin toisistaan |

## Kuva ja animaatio

| Päätös | Ehdotti | Päätti | Seuraus |
|---|---|---|---|
| Tulevaisuudet eivät saa näyttää bugilta | O | O | Välkkyvät viuhkat vaihtuivat pysyviin viivoihin |
| Korkeuden pitää tarkoittaa yhtä asiaa | O | O | Tappoerosta tuli voiton todennäköisyys |
| Yksinäinen viiva on turha, ellei se kerro *miten* | O | O | Syntyi "viimeinen mahdollisuus" |
| Hahmot mukaan kuvina | O | O | Katsoja näkee itse, miksi peli kääntyi |
| Takaisin ydinideaan: mitä olisi voinut käydä | O | O | Syntyi "mitä jos" -haarat |
| Lähtikö joukkue taisteluun vai ajautuiko siihen? | O | O | Liikedata otettiin käyttöön |

## Pelaajan sivu

| Päätös | Ehdotti | Päätti | Seuraus |
|---|---|---|---|
| Ei "arvaa ensin" -ominaisuutta | C ehdotti | O hylkäsi | Ei rakennettu |
| Rankkiarvio pois sivun alusta | O | O | Tilalle kuusi avainlukua |
| Comfort pick enintään kolmelle hahmolle | O huomasi, C rajasi | O | Aiemmin 14 hahmoa 17:stä sai merkin |
| Varmuuden sanat: Sure, Fairly sure, Not sure yet | O:n ihmettely, C:n ehdotus | O | Eron koko ja varmuus erotettiin |
| Väri ei koskaan ainoa vihje | O (värisokea) | O | Hyvä ja huono eroavat myös kirkkaudeltaan ja sanoina |
| Pelin omat ikonit, ei Lucidea | O | O | |
| 50 pelistä 100 peliin | C | O | Yksi iso ero katosi kokonaan |
| Tapasopimusta ei rakenneta testatuilla säännöillä | C testin jälkeen | avoin | Ks. kokeet.md |

## Agentit

| Päätös | Ehdotti | Päätti | Seuraus |
|---|---|---|---|
| Kaksi roolia arvioimaan sivua: pro-pelaaja ja koutsi | O | O | Löysivät virheitä kertoimista ja ehdottivat kuolematutkaa |
| Oma Deadlock-asiantuntija, joka käyttää tuoreita lähteitä | O | O | Löysi kaksi asiavirhettä ja kymmenkunta harhaanjohtavaa tekstiä. Claude tarkisti päälöydökset datasta ja Valven muutoslistasta ennen korjausta |
| Oma UI-agentti | O | O | 13 löydöstä 12 korjattiin. Puhelimen aikajana jäi, koska se vaatii oman asettelun |
| Paremmat kehykset kaikkeen | O | O | Agentti ehdotti kolme vaihtoehtoa. Valittiin "ovet ja liput": porrastettu messinkiovi hahmolle ja lippumainen reuna riveille |
| Koristeviivat osioiden väliin | UI-agentti | C hylkäsi | O oli kieltänyt koristeviivat |
| Enemmän otteluita | O | O | 900 → 3 600. Uskottavampi testi, pieni parannus |
| Designer-agentti, joka tekee yhden osan kerrallaan | O | O | Luonnostelee Paperiin (tiedosto DL Futures). Claude vie valitun version koodiin |

## Etusivu ja luettavuus (23.12.2026)

| Päätös | Ehdotti | Päätti | Seuraus |
|---|---|---|---|
| Hero uusiksi, koska entinen oli tylsä | O | O | Designer-agentti teki kolme vaihtoehtoa. C valitsi "Two futures": sama ottelu haarautuu voittoihin ja häviöihin. Muut: koko ottelu kuvan leveydeltä ja nyrkkeilyjuliste |
| Toinen versio herosta: ensimmäinen oli sekava, otsikko pieni ja hahmokuvat huonoja | O | O | C:n valinta "Two futures" yritti näyttää viisi asiaa kerralla. Nyt iso otsikko, yksi kuva ja 24 tulevaisuutta 120:n sijaan |
| Otsikossa osa eri koossa, ja "worth" viestii epävarmuutta slotin tapaan | O | O | "worth it?" on kolminkertainen ja pyörähtää sanojen "close", "lucky" ja "smart" ohi. Kokeiltiin myös pysyvästi näkyviä naapurisanoja: näyttivät bugilta |
| Viivat ovat koko tuotteen tunnus: paksu on se mitä kävi, ohuet se mitä olisi voinut käydä | O | O | Sama kieli herossa, logossa ja myöhemmin tapaustutkimuksen aikajanassa. C kokeili herossa yhtä väriä, mutta O palautti värit: ilman niitä kuva oli liian väritön. Voitto ja häviö ovat nyt samat värit kuin muuallakin, myös logossa |
| Uusi nimi, "Futures" ei kelpaa | O | avoin | Ehdolla Second Guess, Forkline ja Splitline |
| Logo, jonka saa animoitua | O | O | Haarautuva viiva. Ensimmäinen versio kolmella ohuella viivalla näytti pienenä höyheneltä |
| Navigaatio, jota herossa ei ollut lainkaan | O huomasi | O | Sama navi kaikilla sivuilla: Players, Tournaments, Accuracy, Questions |
| Mitattujen pelien määrä näkyviin, turnaukset erikseen | O | O | 776 turnausottelua haettiin ja malli testattiin niillä ensimmäistä kertaa |
| Kysymykset ja vastaukset etusivulle | O | O | Mukana myös taulukko siitä, pitävätkö prosentit |
| Lyhyemmät tekstit ilman että olennaista katoaa | O | O | Selitykset siirtyivät avattaviin kohtiin |
| Pääotsikoiden väliin enemmän ilmaa, alaotsikoiden vähemmän | O | O | |
| Oma taustaväri comfort pickeille ja uusille hahmoille | O | O | Messinki ja sininen, oletus vihreä. Merkintä lukee myös tekstinä |
| Ei kehystä kuvalle, joka on jo kortin sisällä | O | O | C oli kehystänyt kaiken. Kehys jäi vain yksin seisoville hahmoille |
| Kolme tuomiota samoilla väreillä kaikkialla: Worth it, Close call, Bad idea | O | O | C lisäsi merkit ▲ ▬ ▼, jotta väriä ei tarvita. Sanat ja rajat ovat yhdessä tiedostossa, `web/verdicts.js` |
| Voiton väri otsikon sanaan "worth it?" | O | O | Kela pyörii nyt tuomioiden läpi omilla väreillään |
| Pelin vaijerit mukaan ulkoasuun | O | O | C: tuomiot roikkuvat vaijerista, ja pelaajasivulla vaijerin kulkija näyttää, mitä osiota luetaan. Vaijeri on messinkiä, koska paksu vaalea viiva tarkoittaa aina oikeaa ottelua |
| Osioille omat taustat yhden tumman sijaan | O | O | Yötaivas, pelaajan hahmon värit, katu ja paperi. Kuvat ovat pelin omia |
| Mallin puutteet testataan ennen lisäämistä | O kysyi | C | Kahdestatoista tiedosta yksi kelpasi |
| Kela ei saa alkaa sanasta "worth it", ja sivut tulevat sisään pehmeästi | O | O | Emil Kowalskin `choreograph`-ohjeella: otsikko johtaa, muut seuraavat lyhyemmin. Etusivun osiot tulevat rullatessa kerran, pelaajan ja pelin sivu nopeasti yhtenä kokonaisuutena |
| Vertailu, otteluruudut ja taistelun teksti olivat ahtaita | O | O | Korttien väli 8 → 16 px, vertailun sisäreuna 16 → 32 px, teksti selvästi irti prosentista. Pelin kuva on korkeampi: 744 → 832 |
| Hahmojen nimet pelin omilla kirjaimilla, ja kortit Statlockerin vinojen paneelien tapaan | O | O | Nimilogot ovat pelin aineistoa ja kaikille 44 hahmolle. Vinot paneelit korvasivat messinkiovet. Taustaväri kertoo yhä comfort pickin ja uuden hahmon |
| Hahmot nousevat ulos korteista, ja kaikki samassa mittakaavassa | O | O | Kuvat olivat valmiiksi taustattomia, joten uusia ei tarvittu. Omistaja huomasi, että levein kortti suurensi hahmoaan: koko tulee nyt korkeudesta, ei kortin leveydestä |
| "worth it?" on neonkyltti, joka välkähtää päälle, kun kela pysähtyy | O | O | Muut sanat ovat täytettyjä, ja vain vastaus on neonputkea (O: ensin kaikki olivat ääriviivoja). Kaksi välähdystä ja sitten palaa: jatkuva välkkyminen häiritsisi lukemista, ja nopea välke voi olla haitallista |
| Sama footer kaikille sivuille | O | C | Kaupungin siluetti nousee footerista. Vain se, mitä tarvitaan: logo, lause, navi, datan lähde ja Valve-maininta. Ei tyhjiä linkkejä sivuille, joita ei ole |
| Questions → FAQ, paremmat nuolet ja animoitu avautuminen | O | O | Emil Kowalskin `animate`-ohje: korkeus ja läpinäkyvyys 200 ms, ei pidempään. Nuoli kääntyy samassa tahdissa. Sama kaikissa avattavissa teksteissä |
| Taulukoiden kaksoisviiva pois | O huomasi | O | C oli tehnyt sen koristeeksi, mutta se näytti virheeltä |
| Kuolemakartta näyttää, ketkä viholliset joukkue näki | C | O | O kysyi ensin, saako FAQ:n puuttuvat tiedot datasta. Ilman tallennetta kartta sanoo, ettei tieto ole saatavilla |
| Solomon selittämään, pitävätkö kertoimet | O | O | Shakinpelaaja sopii ennustamiseen. C valitsi kuvan, jossa hän korjaa lasejaan |
| Solomonille sama kortti kuin hahmoille | O | O | O huomasi ensin suorat leikkausreunat. C:n shakkiruututausta ei ollut sama kuin profiileissa, joten se vaihtui |
| Heron paksu viiva saa edellä olevan joukkueen värin | O | O | Sama sääntö kuin aikajanalla. C luuli ensin, että kyse oli luvuista ja viivojen päistä, ja perui ne |
| Taistelun kolme lukua pysyvät kuvan sisällä | O huomasi | O | Kun kaikki luvut olivat lähellä nollaa, alin valui pelaajarivin päälle. Nyt ne väistävät ylöspäin |
| Heron pelimäärä: "Built on … and tested in …", ja testin taisteluille pelimäärät | O | O | O ihmetteli, miksi 52 518 pelistä on vain 5 644 taistelua. Luvut olivat oikein, mutta sivu ei kertonut, että testissä on 1 200 julkista ja 639 turnauspeliä |
| Logo F-kirjaimeksi, joka syntyy laneista | O | O | [Kierros 1](logo/ehdotukset.svg): O hylkäsi, ei liittynyt kuvaajaan eikä laneihin. [Kierros 2](logo/ehdotukset-2.svg): O valitsi C:n, C suositteli D:tä. [Kierros 3](logo/ehdotukset-3.svg) ja [4](logo/ehdotus-4.svg): O:n mielestä C näytti "vaan SVG:ltä", joten tasapaksut viivat vaihtuivat toisiinsa leikattuihin muotoihin. O halusi modernimman, joten [kierros 5](logo/ehdotukset-5.svg): paksut muodot, ei koristeita, tekstinä Barlow. O valitsi ykkösen mutta huomasi, etteivät kaarien säteet sopineet yhteen, joten [kierros 6](logo/ehdotukset-6.svg): kaarilla on sama keskipiste ja rako on kaikkialla yhtä leveä. O valitsi B:n, ja se vaihdettiin sivustolle |
| Pelikortteihin karttatausta | O | O | Kortit näyttivät samalta kuin avainluvut. C lisäsi, että kartta näyttää kohdan, jossa peli kääntyi (kaatuneiden keskeisin paikka), jotta kortit eivät ole samanlaisia keskenään |
| Vertailupalkit haarautuviksi viivoiksi | O | C | O: palkit olivat geneerisiä, ja vinoneliö luettiin pelaajaksi, vaikka se oli kaikkien keskiarvo. Nyt sama kuva-aihe kuin herossa, nimet viivojen päissä ja viuhka, joka näyttää sattuman osuuden |
| Katselutila: koko peli kartalla ilman pysähdyksiä | O | O | Selittävä versio pysähtyi ja zoomasi, joten pelistä oli vaikea hahmottaa, mitä tapahtuu. C: oma sivu, paikallaan pysyvä kartta, zoomaus vain valitsemalla pelaaja, ja selitys vasta klikkaamalla |
| Kaikki seuraa yhtä pelikelloa | C | O | Liian pitkä klippi menisi heti eri tahtiin, jos video ja kartta vain käynnistettäisiin yhtä aikaa. Myöhemmin video voi ohjata samaa kelloa |
| Taistelun tuomio ilman lopputulosta katselutilassa | – | C | Muuten teksti kertoisi, miten taistelussa kävi, ennen kuin se on nähty |
| Oma klippi katselutilaan | O | O | Video on kellon isäntä ja kartta seuraa. Kohta kerrotaan valitsemalla oma kuolema tai tappo tai kirjoittamalla pelikello, joten klipin pituudella ei ole väliä. Video ei lähde koneelta |
| Pelaajien esineet katselutilaan | O | O | Koko varustus kasvaa pelin edetessä. Datasta tarkistettiin ensin, että päivitetyn esineen vanha osa katoaa oikealla hetkellä |
| Latausluurangot | O | O | Footer vilahti näkyviin ja selitetty peli oli hetken musta. Tyhjät muodot ovat mitatusti saman kokoisia kuin valmis sivu |
| Etusivun pelaajista analytiikkakortit | O | O | Nimi, rankki ja tulos eivät kertoneet mitään. C valitsi neljä asiaa: vahvuus, parannettava, taistelut kertoimiin verrattuna ja suunta |
| Ensin pieni demo Kevinille ja Mikolle | O | O | Palaute ennen kuin rakennetaan profiilien luomista, taustapalvelua tai scoreboardeja. C: demoon menee vain lueteltu sisältö, eikä sitä saa löytää hakukoneista |
| Julkaisu Cloudflare Pagesiin ja scoreboardit | O | avoin | Ensin pitää päättää, keiden sivut näytetään ja miten uudet lasketaan |
| Hahmot ilman häivytystä ja isompina kartan päällä | O | O | Häivytys peitti sen, että osa kuvista on katkaistu suoraan olkapäästä. Nyt katkaistu puoli on kortin reunassa, ja kuva peilataan tarvittaessa |
| Pelikorteille oma väri | O | O | Messinki: vaaleampi kuin avainluvut, eikä punainen tai turkoosi, jotka tarkoittavat häviötä ja voittoa |
| Kolme viimeisintä peliä pelaajasivun alkuun | O | O | Pelin aikajana on tuotteen ydin, mutta ottelulista oli noin kolmanneksen verran alaspäin yli 12 000 pikselin sivulla, eikä sinne eksynyt |
| GitHubiin nimi Futures, ei vanhaa työnimeä | O | O | Vanhat Rocket League -suunnitelmat siirtyivät `private/`-kansioon. Nimi ei kertonut Deadlockista |
| Sivu kertoo, miksi juuri 40 % riittää | O huomasi | O | Selitys oli jo sivulla, mutta pitkänä tekstinä alhaalla, eikä O löytänyt sitä. Nyt voiton hyöty ja häviön hinta näkyvät laskuna ja taistelun kohdalla |
| Simuloitu peli ei voi päättyä ennen kuin oikea on voinut | O huomasi | O | Oikea virhe simulaattorissa, jota omat mittaukset eivät olleet nostaneet esiin. Harvinaiset mutta mahdolliset aikaiset loput jäivät |
| Ohuet viivat selitetään | O kysyi, ovatko ne oikeasti mahdollisia | C | Mikään sivu ei kertonut, että ne ovat simuloituja ja katkoviivat oikeista peleistä |
| Automaattiset testit GitHubiin | O mainitsi alussa, C ehdotti | O | Python- ja sivutestit ajetaan jokaisesta muutoksesta kahdella Python-versiolla |
| Nimeksi Deadlock Futures | C ehdotti, O huomasi puutteen | O | Peli selviää heti nimestä. Logon vieressä lukee yhä Futures, joten logoa ei tarvinnut muuttaa |
| Ammattimainen README ja tekninen kuvaus malleista | O | O | Luvut tulevat mittaustiedostoista, ja mukana on myös se, mikä ei toiminut |
| Pelaajien julkisia nimiä ja tunnuksia ei tarvitse piilottaa | O | O | C oli poistamassa niitä. Samat tiedot näkyvät tilastosivuilla |
| Virheet isoina ja oma 404-sivu | O | O | Solomon pitelee päätään. Joka virhe kertoo, mitä tehdä seuraavaksi |

## Missä Claude oli väärässä

- Sanoi mid bossia käännekohdaksi, vaikka käänne oli sitä edeltänyt taistelu.
- Sanoi, että taistelu ei ratkaissut peliä. Neljä viidestä menetyksestä tuli, kun joukkue oli kuollut.
- Väitti lopputulosta yhden 25:stä tapaukseksi. Oikeissa peleissä se oli noin yksi 15:stä.
- Kutsui taisteluun lähtöä "lähes tasapeliksi". Omistajan vaisto, että yleensä kannattaa jäädä pois,
  oli oikeampi.
- Käytti samaa väriä voitolle ja koristeelle, vaikka omistaja ei erota värejä hyvin.
- Piti kaverisääntöä huonona, koska tilanne on harvinainen. Omistaja huomautti, että harvinaisuus tekee
  siitä huonon mittarin mutta ei huonoa neuvoa.
- Kertoi tappion syyksi "Patronin" menetyksen, vaikka kyse oli vasta sen ensimmäisestä vaiheesta. Peli
  jatkuu sen jälkeen noin puolitoista minuuttia, ja noin 8 % sen menettäneistä voittaa silti.
  Deadlock-asiantuntija-agentti löysi tämän.
- Kuvasi mid bossin palkinnon niin kuin se oli ennen lokakuuta 2026.
- Kutsui harvaa kaverista eroamista kaverin vahvuudeksi. Samoilla hahmoilla verrattuna ero ei ole varma.
- Valitsi designer-agentin hero-ehdotuksen katsomatta sitä leveällä näytöllä. Kuvat katkesivat kesken
  tyhjän, ja kokonaisuus oli omistajan mielestä sotkuinen.
- Laittoi otsikon kelan alkuun saman "worth it?" -sanan, johon se pysähtyy. Omistaja huomasi heti sivun avatessaan.
