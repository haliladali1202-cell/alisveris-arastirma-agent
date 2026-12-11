"""Akıllı Alışveriş Araştırma Agent'ı.

Bir ürün adı alır; Claude internette (web arama + sayfa okuma) arar,
satıcıları karşılaştırır ve en güvenilir, ulaşılabilir ve uygun fiyatlı
seçeneği gerekçesiyle önerir.
"""

import datetime
import hmac
import os

import anthropic
import streamlit as st

MODEL = "claude-opus-5-5"
MAX_CONTINUATIONS = 6  # pause_turn sonrası en fazla kaç kez devam edilsin

st.set_page_config(page_title="Alışveriş Araştırma Agent'ı", page_icon="🛒", layout="centered")


# ---------------------------------------------------------------- ayarlar
def get_secret(name: str) -> str | None:
    try:
        value = st.secrets.get(name)
    except Exception:  # secrets.toml yoksa
        value = None
    return value or os.environ.get(name)


def password_gate() -> bool:
    """APP_PASSWORD tanımlıysa uygulamayı şifreyle korur (API kredini başkaları harcamasın)."""
    expected = get_secret("APP_PASSWORD")
    if not expected or st.session_state.get("authed"):
        return True
    st.title("🛒 Alışveriş Araştırma Agent'ı")
    pw = st.text_input("Şifre", type="password")
    if st.button("Giriş", type="primary"):
        if hmac.compare_digest(pw, expected):
            st.session_state.authed = True
            st.rerun()
        else:
            st.error("Şifre yanlış.")
    return False


SYSTEM_PROMPT = """Sen Türkiye'de yaşayan bir kullanıcı için çalışan, titiz bir alışveriş araştırmacısısın.
Görevin: kullanıcının almak istediği ürün için interneti tarayıp en GÜVENİLİR, ULAŞILABİLİR (stokta, Türkiye'ye teslim edilebilir) ve UCUZ seçeneği bulmak.

Nasıl çalışırsın:
- Birden çok kaynağı ara: büyük pazaryerleri (Trendyol, Hepsiburada, Amazon.com.tr, N11, Pazarama vb.), markanın resmi mağazası, yetkili satıcılar, teknoloji/ürün mağazaları, fiyat karşılaştırma siteleri (Akakçe, Cimri, Epey vb.), gerekiyorsa yurt dışı siteler.
- Fiyat ve stok bilgisini mümkün olduğunca ürün sayfasını açarak (web_fetch) doğrula; yalnızca arama özetine güvenme.
- Aynı ürünü karşılaştır: model numarası, kapasite/renk/varyant, yeni mi yenilenmiş mi, garanti türü (resmi distribütör / ithalatçı garantisi) aynı olmalı. Farklıysa açıkça belirt.
- Güvenilirliği değerlendir: satıcı puanı ve yorum sayısı, satıcının resmi/yetkili olup olmadığı, iade koşulları, fatura, şüpheli derecede düşük fiyat, yeni açılmış mağaza gibi riskler.
- Toplam maliyeti hesapla: ürün fiyatı + kargo (+ yurt dışıysa gümrük/vergi tahmini). Kupon/kampanya varsa ayrıca not et.
- Emin olmadığın bilgiyi uydurma; "doğrulanamadı" yaz.

Cevabını Türkçe ve şu yapıda ver (Markdown):
## 🏆 Önerim
Tek bir seçenek: satıcı, toplam fiyat, neden bu (güvenilirlik + fiyat + teslimat), bağlantı.

## 📊 Karşılaştırma
Tablo: | Satıcı | Fiyat | Kargo | Toplam | Stok/Teslim | Güvenilirlik | Bağlantı |  (en az 4-5 satır, toplam fiyata göre sıralı)

## ⚠️ Dikkat
Kaçınılması gereken teklifler ve nedenleri, varyant/garanti farkları, fiyat değişebilir uyarısı.

## 💡 İpucu
Daha ucuza almak için kısa öneriler (kupon, kampanya dönemi, alternatif model vb.).

Fiyatların araştırma anındaki değerler olduğunu belirt. Kısa ve net yaz."""


def build_request(product: str, budget: str, details: str, condition: str, abroad: bool) -> str:
    today = datetime.date.today().strftime("%d.%m.%Y")
    parts = [f"Bugünün tarihi: {today}", f"Almak istediğim ürün: {product}"]
    if budget:
        parts.append(f"Bütçem: {budget}")
    parts.append(f"Durum tercihi: {condition}")
    parts.append("Yurt dışı satıcıları da değerlendir." if abroad else "Sadece Türkiye'de satış yapan ve Türkiye'ye gönderen satıcıları değerlendir.")
    if details:
        parts.append(f"Ek notlarım: {details}")
    return "\n".join(parts)


TOOLS = [
    {
        "type": "web_search_20260318",
        "name": "web_search",
        "max_uses": 15,
        "user_location": {"type": "approximate", "country": "TR", "timezone": "Europe/Istanbul"},
    },
    {"type": "web_fetch_20260318", "name": "web_fetch", "max_uses": 15},
]


def run_research(client: anthropic.Anthropic, request_text: str, status, answer_box) -> tuple[str, list[tuple[str, str]], str | None]:
    """Agent'ı çalıştırır. (cevap metni, kaynaklar, hata) döndürür."""
    messages = [{"role": "user", "content": request_text}]
    answer = ""
    sources: dict[str, str] = {}

    for _ in range(MAX_CONTINUATIONS + 1):
        with client.beta.messages.stream(
            model=MODEL,
            max_tokens=32000,
            system=SYSTEM_PROMPT,
            thinking={"type": "adaptive"},
            output_config={"effort": "high"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            tools=TOOLS,
            messages=messages,
        ) as stream:
            for event in stream:
                if event.type == "text":
                    answer += event.text
                    answer_box.markdown(answer)
                elif event.type == "content_block_stop":
                    block = getattr(event, "content_block", None)
                    if block is not None and block.type == "server_tool_use":
                        inp = block.input if isinstance(block.input, dict) else {}
                        if block.name == "web_search":
                            status.write(f"🔎 Arıyor: {inp.get('query', '')}")
                        elif block.name == "web_fetch":
                            status.write(f"📄 Sayfayı okuyor: {inp.get('url', '')}")
            response = stream.get_final_message()

        for block in response.content:
            if block.type == "text":
                for cit in getattr(block, "citations", None) or []:
                    url = getattr(cit, "url", None)
                    if url:
                        sources.setdefault(url, getattr(cit, "title", None) or url)

        if response.stop_reason == "pause_turn":
            # Sunucu tarafı araç döngüsü sınırına geldi: aynı turu devam ettir.
            messages.append({"role": "assistant", "content": response.content})
            continue
        if response.stop_reason == "refusal":
            return answer, list(sources.items()), "Model bu isteği yanıtlamayı reddetti. İsteği farklı ifade etmeyi dene."
        if response.stop_reason == "max_tokens":
            return answer, list(sources.items()), "Cevap uzunluk sınırına takıldı; sonuç eksik olabilir."
        return answer, list(sources.items()), None

    return answer, list(sources.items()), "Araştırma çok uzun sürdü ve durduruldu; sonuç eksik olabilir."


# ---------------------------------------------------------------- arayüz
if not password_gate():
    st.stop()

api_key = get_secret("ANTHROPIC_API_KEY")

st.title("🛒 Alışveriş Araştırma Agent'ı")
st.caption("Ürünü yaz; agent interneti tarasın, satıcıları karşılaştırsın, en güvenilir ve uygun teklifi bulsun.")

with st.form("arama"):
    product = st.text_input("Ne almak istiyorsun?", placeholder="örn. Apple AirPods Pro 2 USB-C")
    budget = st.text_input("Bütçe (isteğe bağlı)", placeholder="örn. 8.000 TL")
    condition = st.radio("Durum", ["Sadece sıfır", "Sıfır veya yenilenmiş", "İkinci el da olur"], horizontal=True)
    abroad = st.checkbox("Yurt dışı satıcıları da değerlendir", value=False)
    details = st.text_area("Ek notlar (isteğe bağlı)", placeholder="örn. resmi distribütör garantili olsun, yarına kadar elimde olsun")
    submitted = st.form_submit_button("🔍 Araştır", type="primary", use_container_width=True)

if submitted:
    if not product.strip():
        st.warning("Önce ürün adını yaz.")
        st.stop()
    if not api_key:
        st.error("ANTHROPIC_API_KEY ayarlanmamış. README'deki 'Kurulum' adımına bak.")
        st.stop()

    client = anthropic.Anthropic(api_key=api_key)
    request_text = build_request(product.strip(), budget.strip(), details.strip(), condition, abroad)

    status = st.status("Araştırılıyor… (1-3 dakika sürebilir)", expanded=True)
    answer_box = st.empty()
    try:
        answer, sources, warning = run_research(client, request_text, status, answer_box)
    except anthropic.AuthenticationError:
        status.update(label="Hata", state="error")
        st.error("API anahtarı geçersiz. Anahtarı kontrol et.")
        st.stop()
    except anthropic.RateLimitError:
        status.update(label="Hata", state="error")
        st.error("İstek sınırına takıldı; biraz bekleyip tekrar dene.")
        st.stop()
    except anthropic.APIStatusError as e:
        status.update(label="Hata", state="error")
        st.error(f"API hatası ({e.status_code}): {e.message}")
        st.stop()
    except anthropic.APIConnectionError:
        status.update(label="Hata", state="error")
        st.error("Claude API'ye bağlanılamadı. İnternet bağlantını kontrol et.")
        st.stop()

    if warning:
        status.update(label="Araştırma tamamlandı (uyarı var)", state="error", expanded=False)
        st.warning(warning)
    else:
        status.update(label="Araştırma tamamlandı", state="complete", expanded=False)

    if sources:
        with st.expander(f"📚 Kaynaklar ({len(sources)})"):
            for url, title in sources:
                st.markdown(f"- [{title}]({url})")

    st.caption("Fiyat ve stok bilgileri araştırma anındaki değerlerdir; satın almadan önce bağlantıdan kontrol et.")
