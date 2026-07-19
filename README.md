# Mac Pikanäppäimet

Suomenkielinen macOS-sovellus, joka kokoaa pikanäppäimiä ja työohjeita muun muassa Macin perusteisiin, CapCutiin, Photoshopiin, Lightroomiin, Final Cut Prohon, Logic Prohon sekä Microsoft Office -sovelluksiin. Mukana on myös hakutoiminto, automaattiset ehdotukset ja muistipeli.

## Turvallinen GitHub-demo

Sovellus käynnistyy oletuksena tilaan **Demo (simuloitu)**. API-avainkentässä näkyvä arvo

```text
demo-api-avain-ei-oikea
```

on tarkoituksella julkinen valesala-avain. Demotila ei lähetä AI-API-pyyntöä eikä avainta mihinkään palveluun, vaan muodostaa vastauksen sovelluksen paikallisesta pikanäppäintietokannasta.

Ulkoiset Gemini-, Claude- ja ChatGPT-valinnat eivät näy oletuksena. Näin GitHubista ladattu versio ei käytä vahingossa oikeaa API-avainta.

## Käynnistys

Vaatimukset:

- macOS
- Python 3, jossa Tkinter on mukana

Käynnistä:

```bash
python3 pikanappaimet.py
```

Sovellus käyttää vain Pythonin vakiokirjastoa, joten erillistä `pip install` -vaihetta ei tarvita.

## Oikeiden API-palvelujen vapaaehtoinen käyttöönotto

Ota verkkopalvelut näkyviin vain omalla koneellasi:

```bash
PIKANAPPAIMET_ENABLE_LIVE_API=1 python3 pikanappaimet.py
```

Aseta haluamasi palvelun avain ympäristömuuttujaan, esimerkiksi `OPENAI_API_KEY`, `GEMINI_API_KEY` tai `ANTHROPIC_API_KEY`. Älä kirjoita oikeaa avainta lähdekoodiin tai commitoi `.env`-tiedostoa.

`.env.example` sisältää ainoastaan esimerkkiarvoja. Sovellus ei lataa tiedostoa automaattisesti.

## Testit

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile pikanappaimet.py
```

GitHub Actions suorittaa samat tarkistukset macOS-ympäristössä.
