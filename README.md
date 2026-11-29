# Park Simülatörü

Python ve Pygame ile geliştirilmiş 2B bir park etme simülatörü. Prosedürel olarak oluşturulan bir otoparkta araba sür ve park etmiş arabalara ya da otopark sınırına çarpmadan boş bir yere park etmeye çalış.

Bu, geliştirme aşamasındaki bir prototiptir ve şu anda **klavye ile manuel olarak kontrol edilir**. Henüz bir makine öğrenmesi ajanı uygulanmamıştır.

## Özellikler

- Rastgele oluşturulan otopark boyutları ve dolu park yerleri
- Rastgele başlangıç konumu ve yönü
- İleri ve geri sürüş ile direksiyon kontrolü
- Park etmiş arabalara ve dış sınıra karşı çarpışma denetimi
- Konum ve açı hizalamasına göre başarılı park etme denetimi
- Ayarlanabilir görüş mesafelerine sahip sınırlı oyuncu görüşü
- İnsan oyuncu için isteğe bağlı sensör ışını görünümü
- Başarılı park etmeden sonra artan, çarpışmadan sonra sıfırlanan skor

## Kontroller

- Yukarı Ok	İleri ivmelen
- Aşağı Ok	Geri ivmelen; fren yap
- Sol Ok	Sola dön
- Sağ Ok	Sağa dön
- R	Çarpışma veya başarılı park etme sonrasında yeni bir senaryo oluştur

## Yapılandırma
Ayarları değiştirmek için main.py dosyasının üst kısımlarındaki değerleri düzenle. Örneğin:
- RANDOMIZE: Rastgele harita oluşturmayı etkinleştirir veya devre dışı bırakır.
- RANDOM_SEED: Rastgele senaryo dizisini tekrarlanabilir hâle getirmek için bir sayı belirler.
- SEGMENT_COLUMNS_RANGE, SEGMENT_ROWS_RANGE ve STALLS_PER_ROW_RANGE: Rastgele oluşturulan otopark boyutlarının aralıklarını ayarlar.
- SHOW_SENSOR_RAYS: Sensör ışını görünümünü açar veya kapatır.
- VISION_SECTORS: Oyuncunun görüş açılarını ve mesafelerini ayarlar.

## Gereksinimler

- Python 3
- Pygame 2.6.1

## Kurulum ve çalıştırma

Proje klasöründe sanal ortam oluşturup etkinleştir:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```
Pygame'i yükleyip simülatörü başlat:

```powershell
python -m pip install pygame==2.6.1
python main.py
