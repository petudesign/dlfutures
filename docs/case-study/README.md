# Deadlock Futures: tapaustutkimuksen aineisto

Tähän kerätään, miten Futures syntyi: mitä kokeiltiin, mikä ei toiminut, kuka päätti ja miksi.
Aineistoa täydennetään jokaisen kokeen ja päätöksen jälkeen, ei muistista lopuksi.

| Tiedosto | Mitä siinä on |
|---|---|
| [paatokset.md](paatokset.md) | Päätökset: kuka ehdotti, kuka päätti, mitä siitä seurasi |
| [kokeet.md](kokeet.md) | Mittaukset tuloksineen, myös epäonnistuneet |
| [statlocker.md](statlocker.md) | Suurin kilpailija: mitä otamme, mitä jätämme pois ja miksi |
| [kokeet/](kokeet) | Kokeiden koodi sellaisena kuin se ajettiin |
| [kuvat/](kuvat) | Kuvia eri vaiheista aikajärjestyksessä |
| `private/` | Koko keskustelu ja kuvat, joissa on kavereiden tietoja. Ei mene GitHubiin. |

## Tarina lyhyesti

1. **Alku (22.12.2026).** Kansiossa oli suunnitelma Rocket League -analytiikasta mutta ei koodia.
   Omistaja ei pelannut peliä itse ja halusi projektin, josta oppii: ennustamista, tuotesuunnittelua
   ja agenttien ohjaamista.
2. **Pelin vaihto.** Rocket League → CS2 → Deadlock. Deadlockin avoin data ratkaisi.
3. **Monta ideaa hylättiin tai muuttui** ennen ensimmäistä koodiriviä: sumu, haamut, puhetta
   kuunteleva agentti, kello, Rookie Mode ja muita. Useimmat kaatuivat omistajan kysymykseen "mitä
   katsoja tästä oppii?"
4. **Lähetysgrafiikka.** "10 000 tulevaisuutta": simulaattori ja animaatio Night Shift -turnaukselle.
5. **Käänne.** Omistaja jätti hackathonin sivuun ja vaihtoi yleisön: jokainen katsoo **omia** pelejään.
6. **Tuote.** Kaksi kaveria toi oikeat kysymykset. Syntyi pelaajasivu, jossa joka luvulla on vertailu
   ja varmuus.
7. **Yllätys (23.12.2026).** Ennen tapasopimuksen rakentamista testattiin sen säännöt.
   Perääntyminen vähensi kuolemia mutta ei auttanut voittamaan, joten ominaisuutta ei rakennettu.

## Teemat, jotka kantavat tarinaa

- **Koe ennen ominaisuutta.** Riskikäyrä rakennettiin, koska koe onnistui. Tapasopimusta ei, koska
  koe näytti sen opettavan väärää asiaa.
- **Kokematon omistaja löysi virheet.** Kysymykset "eikö 45 ole muka 2 % isompi kuin 44?" ja "onko
  1:25 ihan totta?" paljastivat oikeita virheitä. Jälkimmäinen oli oikeasti noin 1:15.
- **Varmuus on osa käyttöliittymää.** Ero, varmuus ja se, mistä ero tulee, ovat kolme eri asiaa.
- **Tekoäly oli usein liian varma.** Korjaukset on kirjattu, ei siivottu pois.

## Mitä vielä puuttuu tapaustutkimuksesta

- Ulkopuolisen käyttäjän reaktio: kumpikaan kaveri ei ole vielä kirjannut, mitä sivu heille opetti.
- Vahvan Deadlock-pelaajan arvio neuvoista. Asiantuntija-agentti ei korvaa sitä.
- Julkaisu: sivu toimii vain omistajan koneella.
