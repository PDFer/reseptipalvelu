# Reseptipalvelu

Flask-kayttoliittyma resepteille ja Grocyn ateriasuunnitelmalle.

## Kaynnistys

Luo `.env` kopioimalla `.env.example` ja aseta Grocyn API-avain. Oletusarvoinen
Grocyn osoite on `https://grocy.home`; muuta `GROCY_URL` tarvittaessa.
`GROCY_CA_BUNDLE` voi osoittaa paikallisen CA-sertifikaatin PEM-tiedostoon.
Tyhjana se kayttaa Pythonin jarjestelman luottamusvarastoa.

Paikallisesti:

```sh
./dev.sh
```

Docker Composella:

```sh
docker compose up --build
```

Sovellus kuuntelee porttia 5000 (kehitysskriptissa porttia 5001).

## Testit

```sh
python -m unittest discover -s tests
```
