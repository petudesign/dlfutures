# Kokeet ja tulokset

Mallit testattiin otteluilla, joita ne eivät olleet nähneet. Brier on ennusteen virhe: pienempi on
parempi, ja kolikonheitto saa 0,25.

| Koe | Tulos | Mitä siitä seurasi |
|---|---|---|
| Hahmojen voitto-% ottelun keston mukaan, noin 4,7 milj. ottelua | Rat King 62 → 52 %, Victor 49 → 55 % | Ilmiö on oikea, kello rakennettiin |
| Löytyykö kellosta tarina joka ottelussa? | Vain 2 ottelussa 10:stä | Tilalle ratkaiseva hetki, joka löytyi kaikista 10:stä |
| Parantavatko hahmot voittoennustetta? | 0,194 → 0,186 | Lisättiin |
| Parantavatko sielut? | Niin vähän, että se voi olla sattumaa | **Ei lisätty** |
| Simuloitu tappio vastaan 2 746 oikeaa | Simulaattori 57 %, todellisuus 50 % | Ruudulle vaihdettiin oikeiden otteluiden luvut |
| Ennustaako rankkiarvio tulevia pelejä? 2 679 pelaajaa | Paras kolmannes voitti 52 %, heikoin 49 % | **Heikko**, siirrettiin sivun loppuun |
| Montako väärää hälytystä "Lately" antaa? | Sekoitetuista peleistä löytyi muutos noin joka neljännellä kerralla | Varoitus sivulle |
| Kaksi yhtäaikaista taistelua erikseen | 0,183 → 0,174 | Korjattiin |
| Voiko kuoleman ennustaa 10 s etukäteen? | Kyllä: sanoi 25 %, kuoli 24 %. Varoitus vähintään 5 s ennen 57 %:ssa kuolemista | Riskikäyrä rakennettiin, mutta selitykseksi eikä hälyttimeksi |

## Yllättävä tulos: perääntyminen pitää hengissä mutta ei voita pelejä

*23.12.2026, 900 huipputason ja 600 muun tason ottelua. Koodi:
[rules.py](kokeet/rules.py), [rules_fit.py](kokeet/rules_fit.py), [rules_when.py](kokeet/rules_when.py).*

**Oletus:** pelaajalle voi antaa yhden säännön, esimerkiksi "peräänny alivoimalla", ja seurata sitä.

**Tulos:** viisi sääntöä kuudesta vähensi omia kuolemia 6–11 prosenttiyksikköä mutta *laski* joukkueen
voittomahdollisuutta 0,4–0,7 yksikköä. Myös vihollisia kuoli vähemmän.

**Päätös:** ominaisuutta ei rakennettu. Se olisi opettanut pelaamaan liian varovasti.

**Rajoitus:** tämä on vertailu, ei todiste syystä. Pelaaja voi jäädä siksi, että hänellä on kyvyt
valmiina, ja 4 ensimmäisen sekunnin aikana kuolleet puuttuvat.

## Jatkokoe: tärkein hetki on ennen kuin pelaaja on yksin

*23.12.2026, samat ottelut. Koodi: [part.py](kokeet/part.py). Kokeen aihe tuli omistajan
huomautuksesta.*

Lähtötilanne: 10. minuutin jälkeen pelaaja on kaverin kanssa vihollisen puolella, eikä vihollisia ole
lähellä. Pysyvätkö he yhdessä vai eroavatko he 8 sekunnissa?

| Kun he erosivat | Huipputaso | Muut tasot |
|---|---|---|
| Oma kuolema 40 s aikana | −2,5 ± 1,1 | −2,0 ± 1,4 |
| Joukkueen voittomahdollisuus 2 min päästä | **−1,0 ± 0,6** | **−1,2 ± 0,6** |
| Pelin lopputulos | −0,6 ± 1,7 (ei eroa) | −1,6 ± 1,9 (ei eroa) |

Luvut ovat prosenttiyksikköjä. Kun pelaaja on jo yksin, kaverin luo palaaminen ei muuttanut
voittomahdollisuutta. Eroaminen näyttää siis maksavan enemmän kuin mitä palaaminen korjaa.
Tilanne tulee 4–5 kertaa pelissä. **Rajoitus:** yhdessä pysyvät voivat olla jo matkalla johonkin
hyvään, eikä data kerro sitä.

## Auttaako suurempi aineisto?

*23.12.2026. Testi: 900 uusinta ottelua. Koodi: [curve.py](kokeet/curve.py),
[curve_f.py](kokeet/curve_f.py).*

| Opetusotteluita | Taistelun virhe (Brier) | Kuolemariskin virhe (Brier) |
|---|---|---|
| 150 | 0,1757 | 0,02525 |
| 600 | 0,1756 | 0,02502 |
| 2 700 | **0,1748** | **0,02476** |

**Tulos:** parannus on todellinen mutta pieni. Mallit tarvitsevat ennen kaikkea parempia *tietoja*
(kyvyt, näkyvyys, mistä taistellaan), eivät vain lisää pelejä.

**Päätös:** mallit opetettiin silti 3 600 ottelulla aiemman 900:n sijaan. Testi on nyt
luotettavampi, koska siinä on neljä kertaa enemmän otteluita (1 200).

## Pitävätkö prosentit turnauspeleissä?

*23.12.2026. Aineisto: 776 Deadlock Night Shift -ottelua, joista malli ei ole oppinut mitään.
Koodi: `uv run futures measure`.*

| Malli lupasi suosikille | Julkiset pelit (5 644 taistelua) | Turnaukset (2 800 taistelua) |
|---|---|---|
| 55 % | 57 % | 61 % |
| 65 % | 64 % | 71 % |
| 75 % | 78 % | 81 % |
| 85 % | 86 % | 91 % |
| 93–94 % | 93 % | 97 % |

**Tulos:** mallin järjestys pitää, mutta se on turnauksissa hieman liian varovainen: suosikki voittaa
3–6 prosenttiyksikköä luvattua useammin. Mahdollinen syy on, että hyvä joukkue käyttää etunsa
paremmin. Sitä ei ole testattu. **Päätös:** luvut näytetään etusivulla sellaisinaan.

## Kaverista eroaminen: vahvuus katosi, kun hahmo otettiin huomioon

*23.12.2026. Koodi: [parting.py](../../src/futures/parting.py).*

Kaveri 1 erosi tiimikaverista 4,9 %:ssa tilanteista ja muut samoissa peleissä 7,9 %:ssa. Claude ehti
kutsua sitä vahvuudeksi. Osa hahmoista eroaa kuitenkin luonnostaan harvoin (Paige 4,3 %). Samoilla
hahmoilla saman tason keskiarvo on 5,9 %, eikä ero ole enää varma. **Opetus:** vertaa aina samalla
hahmolla.

## Mitä mallilta puuttui? Kaksitoista tietoa, yksi vuoto ja yksi oikea löytö

*23.12.2026. Opetus 11 276 taistelua, testi 5 644 uudempaa ja 2 800 turnaustaistelua. Koodi:
[fight_facts.py](kokeet/fight_facts.py), [fight_facts_fit2.py](kokeet/fight_facts_fit2.py).*

**Oletus:** kertoimet paranevat, jos malli tietää muutakin kuin pelaajat, elämät ja tavarat.

| Lisätty tieto | Muutos virheeseen (Brier × 10 000), julkiset | Turnaukset |
|---|---|---|
| **Mid bossin vahvistus voimassa (3 min)** | **−25,6** (−36,5…−15,0) | **−15,9** (−29,4…−2,2) |
| Kaatuneet kohteet | −5,4 (−11,4…+1,0) | −3,9 (−11,1…+3,5) |
| Pysyvät vahvistukset | −5,0 (−8,7…−1,4) | +4,0 (+1,6…+6,5) |
| Kykyjen päivitykset | −1,9 (−3,1…−0,7) | −1,4 (−2,9…+0,2) |
| Mitkä hahmot paikalla | +2,8 (−8,3…+14,1) | −13,2 (−27,8…+0,4) |
| Ultimate avattu, aktiiviset tavarat, tulijoiden etäisyys, vaijerilla tulo | ei eroa | ei eroa |
| Monimutkaisempi malli (puut) samoilla tiedoilla | +0,6 (−9,7…+11,9) | +1,6 (−11,3…+15,0) |

**Vuoto:** "omat tornit pystyssä" näytti ylivoimaisesti parhaalta (−206), mutta turnauksissa se
huononsi ennustetta (+170) ja sen etumerkki oli nurinpäin. Syy löytyi datasta: julkisten pelien
listasta puuttuvat voittajan pystyyn jääneet kohteet, joten tieto kertoi pelin lopputuloksen.
Oikein laskettuna, jo kaatuneista kohteista, hyöty katosi. Turnausdata toimi tässä hälyttimenä.
Koodi: [fight_facts_leak.py](kokeet/fight_facts_leak.py).

**Päätös:** malliin lisättiin vain mid bossin vahvistus. Sen haltijalle luvattiin 66 %, ja oikeasti
se voitti 73 %. Virhe laski 0,1771:stä 0,1754:ään. **Rajoitus:** data ei kerro, montako vahvistuksen
kolmesta herätyksestä on jo käytetty, eikä kykyjen latausaikoja tai näkyvyyttä ole lainkaan.

## Saako kykyjen latausajat ja näkyvyyden sittenkin? Kyllä, täydestä tallenteesta

*23.12.2026. Kokeiltu yhdellä ottelulla (Cloud9–Yfp, 151622057). Koodi:
[replay_ask.py](kokeet/replay_ask.py), [replay_vision.py](kokeet/replay_vision.py).*

Omistaja kysyi, saako datasta ne asiat, joita FAQ sanoo puuttuviksi. deadlock-api osaa lukea täyden
tallenteen palvelimellaan ja palauttaa vain kysytyt rivit: noin 0,9 Mt, kun koko tallenne on 299 Mt.

| Tieto | Tulos |
|---|---|
| Ultimaten latausaika | Saatiin kaikille 12 pelaajalle, sekunnin välein |
| Muiden kykyjen latausajat | Kentät ovat tallenteessa, mutta niitä ei vielä haettu |
| Viholliset joukkueen kartalla | Kaikki 6 vihollista joka sekunnilta. Näkyvissä 35–42 % elossaoloajasta |
| Mid bossin vahvistuksen herätykset | Saatiin: 3 → 0 ja myöhemmin 2 → 1 → 0 |
| Mitä yksittäinen pelaaja huomasi tai kuuli | Ei saa. Kartta on joukkueen yhteinen |

**Saatavuus (avain ja tiedosto löytyvät):** opetuspelien otos 52/60, kaverin 1 uusimmat 32/40,
kaverin 2 uusimmat 0/40 (pelattu syyskuussa tai aiemmin), kokeillut turnausottelut 1/4.
**Hinta:** haku kesti 3 minuuttia ja maksoi 20 yksikköä, raja on 2 500 tunnissa.
**Korjaus samana päivänä:** tämä koe luki tallennetta väärin. Tallenteessa on rivi vain silloin, kun
jokin muuttuu, joten "joka 64. rivi" ei ole otos joka sekunnista. Luku 35–42 % ja ultimatejen
"sekunnin välein" eivät siis ole luotettavia. Oikea tapa on alla.
**Avoinna:** parantavatko nämä kertoimia. Aiemmin 12 lisätiedosta vain yksi auttoi selvästi.

## Näkyvyys kuolemakartalle: kaksi väärää lukua ennen oikeaa

*23.12.2026. Koodi: [vision.py](../../src/futures/vision.py).*

**Tarkistus, joka pelasti:** jokainen pelaajan kuolema pitää löytyä tallenteesta samalta sekunnilta kuin
muusta datasta. Muuten pelin näkyvyyttä ei käytetä.

| Yritys | Kuolemat samalla sekunnilla | Vika |
|---|---|---|
| 1. Joka 64. rivi | 0 / 62 | Rivejä on vain muutoksista |
| 2. Sekunnin uusin rivi, aloitusaika vähennetty | 2 / 62 | Tallenteen laskuri alkaa jo ottelun alusta |
| 3. Sekunnin uusin rivi ilman vähennystä | 62 / 62 | – |

**Onko tieto järkevä?** Neljässä ensimmäisessä pelissä (274 tappoa) tappaja oli kuolleen joukkueen
kartalla 20 s ennen 39 %, 10 s ennen 53 %, 5 s ennen 69 % ja 1 s ennen 90 % tapauksista. Elossa oleva
vihollinen näkyi kartalla 38–40 % ajasta.

**Rajoitus:** kartta on joukkueen yhteinen. Se ei kerro, mitä pelaaja huomasi tai kuuli.

**Koko haku (Kevinin 100 peliä):** näkyvyys saatiin 43 pelistä. 44:stä ei löytynyt tallennetta, 11 hylättiin,
koska vain 80–90 % kuolemista osui samalle sekunnille, ja kahdessa palvelin antoi virheen.

| | Kevin | Muut samoissa peleissä |
|---|---|---|
| 8 peliä, 41 kuolemaa: vihollinen puuttui kartalta | 32 % | 43 % |
| 43 peliä, 318 kuolemaa | 45 % | 46 % |

Ensimmäinen ero katosi, kun pelejä tuli lisää.

**Avoinna:** miksi 11 pelissä osa kuolemista on eri sekunnilla. Jos kyse on kellon pienestä erosta, pelit saisi
ehkä mukaan.

## Riittääkö data koko pelin katseluun? Riittää

Aiemmin sivulla näytettiin vain taistelujen liikkeet. Yhdessä mitatussa pelissä (30 min) kaikkien 12 pelaajan
paikka on joka sekunnilta, ja 93,6 % niistä tiedetään noin 20 metrin tarkkuudella. Epävarmat kohdat piirretään
himmeämpinä. Liikkeet ovat omassa tiedostossaan (noin 340 kt per peli), joka ladataan vain katseltaessa.
Ne tehtiin 187 peliin.

**Virhe, jonka testi löysi:** nopea tauko ja jatko käynnisti kellon kahdesti, jolloin peli olisi kulkenut
kaksinkertaista vauhtia.

**Mitä ei näy:** kykyjen käyttö, joukot (troopers) ja se, mitä pelaaja itse näki.

## Klippi ja kartta samassa tahdissa

Kokeiltiin selaimessa tehdyllä 12 sekunnin videolla: kohdistus kuolemaan, toisto, tauko ja kelaus videon omista
napeista, hyppy klipin ulkopuolelle ja paluu sekä klipin loppu. Kartta seurasi joka kohdassa. Oikealla pelivideolla ei
ole vielä kokeiltu.

**Ei toimi:** klippi, josta on leikattu osia keskeltä pois tai jota on hidastettu. Silloin yksi kohta ei riitä.

## Mitä pelaaja kantaa mukanaan?

12 pelissä yhdelläkään ei ollut yli 12 esinettä kerralla, ja kaikki 130 päivitykseen käytettyä osaa katosivat
varustuksesta samalla hetkellä. Esinelistaan voi siis luottaa.

**Selaimen erikoisuus:** kerroinviivan väri katosi, kun viiva oli käynyt piilossa, koska liukuväriä ei piirretty
uudelleen. Viiva piirretään nyt paloina ilman liukuväriä.

## Päättyvätkö simuloidut pelit liian aikaisin? Kyllä, ja se näkyi omistajalle

*23.12.2026. Koodi: [early.py](kokeet/early.py), [early2.py](kokeet/early2.py).*

Omistaja kysyi, miksi viivoja päättyy heti pelin alussa: "luovuttaako toinen heti?" Se oli virhe.

| Peli päättyy | Oikeat (12 665 testipeliä) | Simuloidut ennen |
|---|---|---|
| alle 5 min | 0 % | 1,6 % |
| alle 10 min | 0,2 % | 3,4 % |
| alle 20 min | 1,7 % | 7,2 % |

**Syy:** malli antoi jokaiselle alun puoliminuuttiselle saman 0,19 %:n mahdollisuuden loppua.

| Korjaus | Tulos |
|---|---|
| Pidempi opetus | Aikaiset loput katosivat kokonaan, mutta ennuste loppumisesta huononi (log loss 0,094 → 0,132). **Hylättiin** |
| Loppumisen mahdollisuus korjataan oikeiden pelien mukaan | Lyhimmän kymmenesosan raja 22,2 → 25,2 min, oikeasti 25,3. **Otettiin käyttöön** |

Voittajan ennustamiseen korjaus ei selvästi vaikuttanut: yhdessä 400 pelin otoksessa virhe nousi 0,1967 → 0,1981 ja
toisessa laski 0,1912 → 0,1898. Suorat voittokertoimet, taistelukertoimet ja kuolemariski eivät käytä simulaattoria.

**Mitä alun 51 % tarkoittaa?** Vain hahmoja. Alun kerroin pitää: 41 % sai voittoja 41 % ja 59 % sai 60 %. Se on silti
vain hieman kolikkoa parempi (Brier 0,243, kolikko 0,25).
