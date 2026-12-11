# 🛒 Alışveriş Araştırma Agent'ı

Almak istediğin ürünü yazarsın; agent internette arar, ürün sayfalarını açıp fiyat ve stok bilgisini doğrular,
satıcıları güvenilirlik + toplam fiyat + teslimat açısından karşılaştırır ve tek bir öneri sunar.

- Model: Claude Opus 5.5 (`claude-opus-5-5`), Claude API'nin sunucu tarafı **web arama** ve **web sayfası okuma** araçlarıyla.
- Arayüz: Streamlit (telefonda ve bilgisayarda açılır).

## Kurulum (bilgisayarda)

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .streamlit\secrets.toml.example .streamlit\secrets.toml   # sonra içini doldur
.venv\Scripts\streamlit run app.py
```

API anahtarını https://platform.claude.com adresinden (Claude Console) alırsın. Bu hesap claude.ai aboneliğinden ayrıdır ve kullanım başına ücretlendirilir.

## Telefondan kullanmak için yayınlama (Streamlit Community Cloud, ücretsiz)

1. Bu klasörü GitHub'da yeni bir depoya koy (`secrets.toml` gitmez).
2. https://share.streamlit.io → **Create app** → depoyu ve `app.py`'yi seç.
3. **Advanced settings → Secrets** kısmına `ANTHROPIC_API_KEY` ve `APP_PASSWORD` değerlerini yaz.
4. Verilen adresi telefonda aç, ana ekrana ekle.

## Maliyet

Her araştırma birkaç arama ve sayfa okuması yapar. Web araması 1.000 arama başına 10 $ ücretlidir, üstüne model token ücreti eklenir.
Bir araştırma kabaca birkaç on sent tutar; ürün ve araştırma derinliğine göre değişir.
