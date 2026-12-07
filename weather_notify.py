import json
import os
import time
import urllib.parse
import urllib.request

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

OPEN_METEO_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=21.0285&longitude=105.8542"
    "&daily=weather_code,temperature_2m_max,temperature_2m_min,"
    "apparent_temperature_max,apparent_temperature_min,"
    "precipitation_probability_max,wind_speed_10m_max"
    "&timezone=Asia%2FBangkok&forecast_days=1"
)
AIR_QUALITY_URL = (
    "https://air-quality-api.open-meteo.com/v1/air-quality"
    "?latitude=21.0285&longitude=105.8542"
    "&current=us_aqi,pm2_5,pm10"
    "&timezone=Asia%2FBangkok"
)
WTTR_URL = "https://wttr.in/Hanoi?format=j1"

WEATHER_DESC = {
    0: "Trời quang, nắng đẹp ☀️",
    1: "Ít mây 🌤️",
    2: "Có mây ⛅",
    3: "Nhiều mây, âm u ☁️",
    45: "Có sương mù 🌫️",
    48: "Sương mù dày 🌫️",
    51: "Mưa phùn nhẹ 🌦️",
    53: "Mưa phùn 🌦️",
    55: "Mưa phùn dày 🌧️",
    61: "Mưa nhỏ 🌦️",
    63: "Mưa vừa 🌧️",
    65: "Mưa to ⛈️",
    80: "Mưa rào nhẹ 🌦️",
    81: "Mưa rào 🌧️",
    82: "Mưa rào rất to ⛈️",
    95: "Có dông ⛈️",
    96: "Dông kèm mưa đá ⛈️",
}

def fetch_json(url: str, retries: int = 3, timeout: int = 30) -> dict:
    last_err = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "HanoiWeatherBot/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            last_err = e
            if i < retries - 1:
                time.sleep(3)
    raise last_err

def suggest_clothes(t_min: float, t_max: float, rain_prob: float, wind: float) -> str:
    tips = []
    if t_min < 14:
        tips.append("🧥 Trời rét đậm: mặc áo phao/áo khoác dày, áo giữ nhiệt, quàng khăn.")
    elif t_min < 19:
        tips.append("🧥 Trời se lạnh: mặc áo dài tay + áo khoác vừa (cardigan/hoodie/blazer).")
    elif t_max <= 26:
        tips.append("👕 Thời tiết mát mẻ: áo phông/sơ mi, mang thêm áo khoác mỏng nếu đi sớm.")
    elif t_max <= 32:
        tips.append("👕 Trời hơi ấm/nắng: mặc đồ thoáng mát, thấm hút mồ hôi.")
    else:
        tips.append("☀️ Trời nắng nóng: ưu tiên đồ mỏng nhẹ, thoáng khí, nhớ chống nắng.")

    if rain_prob >= 40:
        tips.append("☔ Khả năng mưa cao — nhớ mang theo ô hoặc áo mưa!")
    if wind >= 25:
        tips.append("💨 Gió khá mạnh — nên mặc áo chắn gió.")
    return "\n".join(tips)

def evaluate_aqi(aqi: float) -> tuple[str, str]:
    if aqi <= 50:
        return "Tốt 🟢", "Không khí trong lành, rất thích hợp để ra ngoài tập thể dục."
    if aqi <= 100:
        return "Trung bình 🟡", "Có thể tập thể dục ngoài trời (nhóm nhạy cảm nên hạn chế gắng sức)."
    if aqi <= 150:
        return "Kém 🟠", "Nên giảm cường độ/thời gian tập ngoài trời; cân nhắc tập trong nhà."
    if aqi <= 200:
        return "Xấu 🔴", "Không nên tập thể dục ngoài trời, hãy chuyển sang tập trong nhà."
    if aqi <= 300:
        return "Rất xấu 🟣", "Tránh ra ngoài tập thể dục, nên ở trong nhà và đeo khẩu trang chống bụi mịn nếu ra đường."
    return "Nguy hại 🟤", "Tuyệt đối tránh vận động ngoài trời!"

def fetch_air_quality() -> tuple[str, str]:
    try:
        cur = fetch_json(AIR_QUALITY_URL)["current"]
        aqi = cur.get("us_aqi")
        pm25 = cur.get("pm2_5")
        if aqi is None:
            return "• Chất lượng không khí: Không có dữ liệu", "Không đủ dữ liệu để đánh giá."
        level, exercise_tip = evaluate_aqi(float(aqi))
        pm25_text = f" (PM2.5: {pm25:.1f} µg/m³)" if pm25 is not None else ""
        return f"• Chất lượng không khí (US AQI): <b>{aqi:.0f}</b> — {level}{pm25_text}", exercise_tip
    except Exception:
        return "• Chất lượng không khí: Tạm thời không lấy được dữ liệu", "Không đủ dữ liệu để đánh giá."

def build_message() -> str:
    try:
        data = fetch_json(OPEN_METEO_URL)["daily"]
        code = data["weather_code"][0]
        t_min = data["temperature_2m_min"][0]
        t_max = data["temperature_2m_max"][0]
        feel_min = data["apparent_temperature_min"][0]
        feel_max = data["apparent_temperature_max"][0]
        rain_prob = data["precipitation_probability_max"][0]
        wind = data["wind_speed_10m_max"][0]
        desc = WEATHER_DESC.get(code, f"Mã thời tiết {code}")
    except Exception:
        # Dự phòng nếu Open-Meteo bị nghẽn mạng
        w = fetch_json(WTTR_URL)
        today = w["weather"][0]
        cur = w["current_condition"][0]
        t_min = float(today["mintempC"])
        t_max = float(today["maxtempC"])
        feel_min = float(cur["FeelsLikeC"])
        feel_max = t_max
        rain_prob = max(float(h.get("chanceofrain", 0)) for h in today["hourly"])
        wind = float(cur["windspeedKmph"])
        desc = cur["weatherDesc"][0]["value"]

    advice = suggest_clothes(t_min, t_max, rain_prob, wind)
    aqi_line, exercise_tip = fetch_air_quality()
    return (
        f"🌅 <b>Chào buổi sáng! Thời tiết Hà Nội hôm nay</b>\n\n"
        f"• Trạng thái: {desc}\n"
        f"• Nhiệt độ: <b>{t_min:.0f}°C – {t_max:.0f}°C</b> (cảm giác {feel_min:.0f}°C – {feel_max:.0f}°C)\n"
        f"• Xác suất mưa: <b>{rain_prob:.0f}%</b>\n"
        f"• Gió tối đa: {wind:.0f} km/h\n"
        f"{aqi_line}\n\n"
        f"🏃 <b>Tập thể dục ngoài trời:</b>\n{exercise_tip}\n\n"
        f"👔 <b>Gợi ý quần áo:</b>\n{advice}"
    )

message = build_message()
tg_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
payload = urllib.parse.urlencode({
    "chat_id": CHAT_ID,
    "text": message,
    "parse_mode": "HTML",
}).encode("utf-8")

req = urllib.request.Request(tg_url, data=payload, method="POST")
with urllib.request.urlopen(req, timeout=30) as resp:
    print("Sent:", resp.status)
