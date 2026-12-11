[English](README.md) | **Türkçe**

# devdoctor

Tanimadigin bir projeye girerken ve projeyi saglikli tutarken kullandigin 5 kucuk terminal araci.

## Kurulum

```bash
pip install git+https://github.com/devyiit/devdoctor
# veya
pipx install git+https://github.com/devyiit/devdoctor
```

## Araclar

### `devdoctor env [yol] [--include-tests]`

**Sorun:** Projedeki ortam degiskeni kullaniminin `.env.example` ve `.env` ile tutarli olup olmadigini bilmiyorsun.

Kodda (`os.getenv`, `os.environ`, `process.env`) kullanilan degiskenleri tarar, `.env.example` ile karsilastirir. Dinamik anahtar kullanimlarini (f-string, degisken) uyari olarak raporlar. Sanal ortamlar (`.venv`, `venv`, `pyvenv.cfg` iceren klasorler), `node_modules`, `site-packages`, build ciktilari ve onbellek klasorleri otomatik atlanir. Git reposunda `git ls-files` kullanir. Test klasorleri varsayilan olarak haric tutulur (`--include-tests` ile taranir).

```
devdoctor env sandbox/work
```

```
                                        env
┌──────────┬───────────────────────────────────────────────────┬──────────┬────────┐
│ Level    │ Message                                           │ File     │   Line │
├──────────┼───────────────────────────────────────────────────┼──────────┼────────┤
│ warning  │ Used in code but not in .env.example: CACHE_TTL   │ app.py   │        │
│ warning  │ Used in code but not in .env.example: SERVICE_URL │ utils.ts │        │
│ info     │ In .env.example but not found in code: REDIS_URL  │          │        │
│ error    │ In .env.example but missing from .env: API_KEY    │          │        │
│ error    │ In .env.example but missing from .env: DEBUG      │          │        │
│ error    │ In .env.example but missing from .env: PORT       │          │        │
│ error    │ In .env.example but missing from .env: REDIS_URL  │          │        │
└──────────┴───────────────────────────────────────────────────┴──────────┴────────┘

Found 7 env vars in code, 6 in .env.example
```

### `devdoctor readme [dosya]`

**Sorun:** README'deki kod ornekleri gercekten calisiyor mu?

README'deki ` ```python ` ve ` ```bash ` bloklarini calistirir, hata verenleri raporlar. Tehlikeli komutlari (rm, sudo, curl|sh vb.) asla calistirmaz.

```
devdoctor readme sandbox/work/README.md
```

```
                                   readme
┌──────────┬────────────────────────────────────────────────┬──────┬────────┐
│ Level    │ Message                                        │ File │   Line │
├──────────┼────────────────────────────────────────────────┼──────┼────────┤
│ error    │ Block 2 (python): ValueError: This should fail │      │        │
│ warning  │ Block 3 (bash): skipped (dangerous command)    │      │        │
└──────────┴────────────────────────────────────────────────┴──────┴────────┘

3 blocks: 1 passed, 2 issues
```

### `devdoctor flaky "<komut>" -n N`

**Sorun:** Testlerin bazen geciyor bazen kaliyor ama hangisi belli degil.

Komutu N kez calistirir, basarisizlik oranini gosterir.

```
devdoctor flaky "python -c \"print(1)\"" -n 5
```

```
                                     flaky
┌──────────┬───────────────────────────────────────────────────┬──────┬────────┐
│ Level    │ Message                                           │ File │   Line │
├──────────┼───────────────────────────────────────────────────┼──────┼────────┤
│ info     │ stable: 5/5 passed, 0/5 failed (failure rate: 0%) │      │        │
└──────────┴───────────────────────────────────────────────────┴──────┴────────┘

Ran 5 times: stable
```

### `devdoctor logs <dosya> [--top N]`

**Sorun:** 10 bin satirlik log dosyasinda asil desenleri goremiyorsun.

Sayi, UUID, IP, zaman damgasi, e-posta, epoch gibi degisken kisimlari maskeler, benzer satirlari gruplar, en sik desenleri gosterir.

```
devdoctor logs sandbox/work/app.log --top 5
```

<!-- output shortened for readability: file path column shows full path at runtime -->

```
                                           logs
┌──────────┬─────────────────────────────────────────────┬──────────────────────┬────────┐
│ Level    │ Message                                     │ File                 │   Line │
├──────────┼─────────────────────────────────────────────┼──────────────────────┼────────┤
│ error    │ [2021x] <TS> ERROR  Connection to <IP>      │ sandbox/work/app.log │      2 │
│          │ timed out after <NUM>ms                     │                      │        │
│ info     │ [2016x] <TS> DEBUG  Cache hit ratio: <NUM>% │ sandbox/work/app.log │      6 │
│ info     │ [2012x] <TS> INFO   Request from <IP>       │ sandbox/work/app.log │      1 │
│          │ processed in <NUM>ms                        │                      │        │
│ info     │ [1987x] <TS> INFO   Cron job <NUM>          │ sandbox/work/app.log │      8 │
│          │ completed in <NUM>ms                        │                      │        │
│ warning  │ [1964x] <TS> WARN   Slow query took <NUM>ms │ sandbox/work/app.log │      4 │
│          │ for user <UUID>                             │                      │        │
└──────────┴─────────────────────────────────────────────┴──────────────────────┴────────┘

10000 lines, 5 unique patterns
```

![devdoctor logs çıktısı](docs/logs.png)

### `devdoctor hotspots [yol] [--html rapor.html] [--max-todos N] [--include-tests] [--include-docs]`

**Sorun:** Projedeki riskli noktalari (cok degisen, cok kisinin dokundugu, eski TODO'lar) goremiyorsun.

Git gecmisinden en cok degisen dosyalari, en cok farkli kisinin dokundugu dosyalari ve en eski TODO/FIXME'leri bulur. `--html` ile tek dosyalik bagimsiz HTML rapor uretir.

```
devdoctor hotspots sandbox/work --html report.html
```

```
                                  hotspots
┌──────────┬────────────────────────────────────────┬──────────────┬────────┐
│ Level    │ Message                                │ File         │   Line │
├──────────┼────────────────────────────────────────┼──────────────┼────────┤
│ info     │ -- Most Changed Files --               │              │        │
│ info     │ 3 changes                              │ utils.py     │        │
│ info     │ 3 changes                              │ main.py      │        │
│ info     │ 1 change                               │ test_main.py │        │
│ info     │ 1 change                               │ config.py    │        │
│ info     │ -- Most Authors --                     │              │        │
│ info     │ 3 authors                              │ utils.py     │        │
│ info     │ 2 authors                              │ main.py      │        │
│ info     │ -- Oldest TODOs/FIXMEs --              │              │        │
│ info     │ [2026-12-12] # FIXME: hardcoded values │ config.py    │      1 │
│ info     │ [2026-12-12] # TODO: add logging       │ main.py      │      2 │
└──────────┴────────────────────────────────────────┴──────────────┴────────┘

4 hotspots, 2 multi-author files, 2 TODOs
```

![devdoctor hotspots çıktısı](docs/hotspots.png)

## Gelistirme

```bash
git clone https://github.com/devyiit/devdoctor
cd devdoctor
pip install -e ".[dev]"
pytest -q
ruff check .
```

## Sinirlamalar

- **env:** Dinamik anahtar olusturma (f-string, degisken) analiz edilemez; uyari olarak raporlanir. Sadece `os.getenv`/`os.environ`/`process.env` kaliplarini tanir. Test klasorleri (`--include-tests`) varsayilan olarak haric tutulur.
- **readme:** Sadece `python` ve `bash/sh` bloklarini calistirir; diger diller "unsupported" olarak atlanir. Bloklar arasinda durum paylasilmaz.
- **logs:** Alisilmadik tarih formatlari veya ozel ID kaliplari maskelenmeyebilir. Cok buyuk dosyalarda (100M+) bellek kullanimi yuksek olabilir.
- **hotspots:** TODO taramasi varsayilan 50 ile sinirli (`--max-todos`). Test klasorleri (`--include-tests`) ve dokuman dosyalari (`--include-docs`) varsayilan olarak haric tutulur. Buyuk repolarda blame cagrilari yavas olabilir.
- **flaky:** Windows'ta ters egik cizgili yollar tirnak icinde verilmelidir.

## Lisans

MIT
