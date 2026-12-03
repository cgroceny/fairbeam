# Linux'ta Fairbeam

Masaüstü önizlemesi **Ubuntu 24.04 LTS x86_64** içindir. openEMS çözücüsü CPU üzerinde
çalışır. Varsayılan misafir modunda hesap gerekmez. Sisteme Python kurmanız da gerekmez.
İsterseniz kaynak koddan derleyip görüntüleyiciyi yerel tarayıcıda kullanabilirsiniz.

## Linux önizlemesini deneyin

AppImage, ayrı imza dosyası ve sağlama toplamları için
[0.9.1-preview.1 ön sürümüne](https://github.com/ismailakdag/fairbeam-releases/releases/tag/v0.9.1-preview.1) bakın.
**Kaynak kodunu** [v0.9.1-preview.1 etiketli Fairbeam deposundan](https://github.com/ismailakdag/fairbeam/tree/v0.9.1-preview.1)
ve [Linux bağımlılıkları ile derleme yönergelerini içeren arşivden](https://github.com/ismailakdag/fairbeam-releases/releases/download/v0.9.1-preview.1/fairbeam-linux-x86_64-sources-1.tar)
edinebilirsiniz. Uygulamayı çalıştırmak için kaynak arşivi gerekmez.

AppImage ve `SHA256SUMS.txt` dosyalarını yazma izniniz olan bir klasöre indirin.
`sha256sum fairbeam_0.9.1-preview.1_linux-x64.AppImage` çıktısını ilgili kayıtla karşılaştırın.
Eşleşiyorsa o klasörde aşağıdaki komutları normal kullanıcı hesabınızla çalıştırın.

```bash
chmod +x fairbeam_0.9.1-preview.1_linux-x64.AppImage
./fairbeam_0.9.1-preview.1_linux-x64.AppImage
```

FUSE, AppImage dosyasını bağlayamazsa içeriğini geçici bir dizine çıkarıp çalıştırın.

```bash
./fairbeam_0.9.1-preview.1_linux-x64.AppImage --appimage-extract-and-run
```

İlk kurulum sırasında internet bağlantısını açık tutun. Fairbeam yönetilen çalışma ortamını
indirir, sabitlenmiş dosyaları doğrular ve yerel sunucuyu başlatır. Misafir olarak devam edin.
Test için projenizin bir kopyasını kullanın. Yalnızca Linux'a yönelik bu önizleme Latest,
Windows ve macOS sürümlerini değiştirmez. Önizlemeleri elle indirin. Otomatik güncelleme
garantisi yoktur.

## Yerel masaüstü desteğinin hazırlık durumu

Önizlemenin yayımı için AppImage imzası, paket içeriği ve ilgili kaynak kodları doğrulanmalıdır.
İlk kurulum herkese açık sabitlenmiş çalışma ortamını indirmeli, kısa bir CPU testi tamamlanmalı
ve paketli GTK/WebKit arayüzü Ubuntu WSL'de Xvfb ile açılmalıdır. Xvfb sanal ekran sağlar.
Yerel iletişim kutuları, erişilebilirlik ve imzalı sürüm yükseltmesi gerçek Ubuntu masaüstünde
ayrıca sınanmalıdır. Dağıtım kayıtları için [#8 numaralı konuya](https://github.com/ismailakdag/fairbeam-releases/issues/8),
kararlı sürümün değişmeyen koşulları için [yayım prosedürüne](RELEASES.md#linux-appimage-publication) bakın.

Kaynak kod iş akışı Debian 13 x86_64 üzerinde test edildi. Deneysel Tauri `.deb` paketi
11 Ekim 2026'da Ubuntu CI paket denetimlerinden geçti. 2 Aralık'ta yönetilen çalışma ortamı,
kaba bir CPU koşusu ve debug AppImage Ubuntu 24.04.5 WSL'de sınandı. Ayrıntılar ve sınırlar
aşağıdadır. İsteğe bağlı hesap desteği Linux'ta oturum bilgilerini bellekte tutar
([ACCOUNTS.md](ACCOUNTS.md)).

İlk doğrulama hedefi olarak **Ubuntu 24.04 LTS x86_64** kullanın; bu, bütün Linux dağıtımlarının
desteklendiği iddiası değildir. Ubuntu, 2029'a kadar standart destek belirtir
([sürüm döngüsü](https://ubuntu.com/about/release-cycle)). Tauri'nin güncel Linux derleme
gereksinimleri WebKitGTK 4.1'i ve sistem geliştirme kütüphanelerini içerir
([Tauri gereksinimleri](https://v2.tauri.app/start/prerequisites/)); openEMS'in ayrı yerel
bağımlılıkları vardır ([openEMS gereksinimleri](https://docs.openems.de/en/latest/install/requirements.html)).
Önceki masaüstü CI işi openEMS ortamını kurmadı veya doğrulamadı. Yeni yerel pakette kaydedilen
gerekli GLIBC sembollerinin en yüksek sürümü 2.38'dir; bu değer paketi tanımlar, AppImage'ın
tamamını veya aynı glibc sürümünü kullanan her dağıtımla uyumluluğu göstermez. 24.04'ten eski
sistemler hedefleniyorsa desteklendiği belirtilen en eski sistem üzerinde derleyin: Tauri,
daha yeni derleme sistemlerinin asgari glibc sürümünü yükseltebileceği konusunda uyarır
([AppImage kılavuzu](https://v2.tauri.app/distribute/appimage/)).

Linux kaynak tespiti, süreç CPU yakınlığını ve görünür cgroup v1/v2 sınırlarını zaten hesaba katar. Kullanılabilir CPU sayısı, yakınlık kümesinin büyüklüğü ile en az bir iş parçacığına yukarı yuvarlanan görünür CPU kotasından küçük olanıyla sınırlanır. Yakınlık bilgisi varsa fiziksel çekirdek tespiti yalnızca izin verilen CPU'ları sayar. Kullanılabilir bellek, sistemin `MemAvailable` değeri ile görünür cgroup sabit RAM sınırına kalan kapasiteden küçük olanıdır; takas belleği ve geri kazanılabilir önbellek bu kapasiteye eklenmez. Çözücünün varsayılan mesh sınırı 40 milyon hücredir; yaklaşık 90 bayt/hücre bellek ön denetimi, elde edilen kullanılabilir bellek tahmininin %60'ı üzerinde uyarır, %90'ı üzerinde çalıştırmayı reddeder. Uygulama CPU yakınlığını değiştirmeden gözlemler.

Bu davranışlar [resources.py](https://github.com/ismailakdag/fairbeam/blob/main/python/fairbeam/resources.py) ve [linux_resources.py](https://github.com/ismailakdag/fairbeam/blob/main/python/fairbeam/linux_resources.py) içinde uygulanmıştır. [test_linux_resources.py](https://github.com/ismailakdag/fairbeam/blob/main/python/tests/test_linux_resources.py) ve [test_resources.py](https://github.com/ismailakdag/fairbeam/blob/main/python/tests/test_resources.py), taklit edilen yakınlık, çekirdek topolojisi ve cgroup dosya sistemi verileriyle kapsam sağlar. Bu testler gerçek bir kaynak kısıtlı konteyner çalıştırmasının kanıtı değildir. Yetki verilmiş bağlama kökünün üstündeki sınırlar görünmez; okunamayan veya bozuk kontrol değerleri uydurulmaz, bilinmiyor kabul edilir. Cgroup verisi yoksa bilinen sistem/yakınlık değerleri kullanılır; dolayısıyla kaynak korumaları gizli kısıtlar altında güvenliği garanti edemez.

Kararlı Linux sürümü için aşağıdaki koşulların tamamı sağlanmalıdır.

1. Yerel paketin bağımlılıklarını, lisans metinlerini ve karşılık gelen kaynakları inceleyin;
   incelenmiş dosyaları Latest'i değiştirmeden yayımlayıp indirilen dosyayı sabitlemeyle karşılaştırın.
2. İmzalı AppImage'ı, kendi bağımlılık kurulumu bulunan temiz bir `main` kaynak etiketinden derleyin.
   İçerdiği yerel masaüstü kütüphanelerinin tam dökümünü çıkarın, lisans bildirimlerini ve karşılık
   gelen kaynakları saklayın; yayımdan önce kapsamı inceleyin. Çözücü paketinin envanteri,
   AppImage'ın GTK/WebKit/GStreamer bağımlılıklarını kapsamaz. Sürüm akışı
   [RELEASES.md](RELEASES.md#linux-appimage-publication) belgesindedir.
3. Gerçek bir Ubuntu masaüstünde yeni kurulum ve çalışma ortamı indirmesini, görüntüleyici
   açılışını, yerel dosya iletişim kutularını, kaba CPU dipol çalıştırmasını, iptal/çıkış sırasında
   süreç temizliğini ve imzalı güncellemeyi doğrulayın; kullanıcının çalışma klasörünün korunduğunu
   da kontrol edin. Kısa işlev testini yeni bir geçici klasörde tutun, `--engine cpu --threads 1`
   veya `2` kullanın ve varsayılan mesh korumasını açık bırakın. Onarımı ve yalnızca uygulamayı
   yenileyen çalışma ortamı güncellemesini de denetleyin; hiçbiri kullanıcının proje dosyalarını
   değiştirmemelidir.
4. Başka dağıtım/sürüm denetimlerini ilk hedef geçtikten sonra ekleyin. AppImage ve asgari glibc
   sembol sürümü; Mint, CachyOS, SuSE veya her WSL imajıyla uyumluluğu kanıtlamaz.

Yönetilen Linux yolu yalnızca CPU kullanır. Bu paket değiştirilmemiş openEMS `12cd91de2`
kullanır; Windows/Mac paketlerindeki yerel CPU yamalarını etkinleştirmez ve Linux GPU desteği eklemez.

## Yönetilen çalışma ortamı paketi

Uygulama, paketlenmiş `runtime/pins.json` dosyasını Rust içinde ayrıştırır; doğrulanmış Linux uv
adresini, SHA-256 özetini, uv ve Python sürümlerini `runtime/setup-runtime-linux.sh` betiğine aktarır.
İlk aşama doğrulanmış uv'yi indirir, yönetilen CPython'ı kurar ve çalışma ortamının sanal ortamını
oluşturur. `curl`, `tar` ve `sha256sum` dahil standart Linux kabuk araçları gerekir; sistem Python'ı,
jq, plutil, derleyici veya `sudo` gerekmez. Windows ve macOS kendi başlangıç betiklerini ve
sabitlemelerini kullanmaya devam eder.

İkinci aşama yerel arşivin özetini ve `linux-x86_64` kimliğini doğrular; özetleri kilitlenmiş Python
bağımlılıklarını ve üç wheel paketini kurar, ardından paketlenmiş Fairbeam Python dosyalarını kopyalar.
İki bağlayıcı wheel paketi, göreli ELF kütüphane yolları kullanan tek bir `fairbeam_openems_libs`
wheel paketini paylaşır. Yönetilen Linux alt süreçleri devralınan `LD_LIBRARY_PATH`/`LD_PRELOAD`
değerlerini temizler; doğrulama, yalnızca uygulama yenilemeleri dahil yüklenen CSXCAD/openEMS
yollarını denetler. Başlangıç kurulumu, çalışma ortamı kökünde veya yönetilen dizinde bağlantıyı
reddeder; kökün üstündeki bir üst dizinin bağlantı olmasına izin verir.

### Yerel paketi derleme

Bildirilen Ubuntu tabanında, aşağıda listelenen yerel geliştirme paketleriyle birlikte `patchelf`,
`binutils`, `dpkg-query` ve CPython 3.13 derleme ortamını kullanın. Bu, kurulu uygulamanın yaptığı
işten ayrı bir bakımcı derlemesidir. Yeni kaynak/kurulum dizinleriyle başlayın; derleyici, dağıtım,
bağımlılık sürümleri ve kaynak arşivlerini sonuç kaydıyla birlikte saklayın.

```bash
build_root="$HOME/fairbeam-linux-pack-build"
project="$build_root/src/openEMS-Project"
prefix="$build_root/prefix"
mkdir -p "$build_root/src" "$prefix"
git clone --no-checkout https://github.com/thliebig/openEMS-Project.git "$project"
git -C "$project" checkout --detach 9f5cdd4d71cae312633ab0b2c1db64867f8c782b
git -C "$project" submodule update --init --checkout fparser CSXCAD openEMS
git -C "$project/openEMS" fetch origin 12cd91de21548987b835ce21f10fd8421d74da78
git -C "$project/openEMS" checkout --detach 12cd91de21548987b835ce21f10fd8421d74da78
test "$(git -C "$project/CSXCAD" rev-parse HEAD)" = bd2c133392d93251b640da1f8e2367163f00b7f5
test "$(git -C "$project/fparser" rev-parse HEAD)" = 4b9c845b449b520c4b8c5f23c74cd04820084f81
for component in fparser CSXCAD openEMS; do
  cmake -S "$project/$component" -B "$build_root/build-$component" \
    -DCMAKE_BUILD_TYPE=Release "-DCMAKE_INSTALL_PREFIX=$prefix" \
    "-DCMAKE_PREFIX_PATH=$prefix" "-DFPARSER_ROOT_DIR=$prefix" "-DCSXCAD_ROOT_DIR=$prefix" \
    "-DCMAKE_INSTALL_RPATH=$prefix/lib;$prefix/lib64"
  cmake --build "$build_root/build-$component" --parallel 2
  cmake --install "$build_root/build-$component"
done
python3.13 -m venv "$prefix/venv"
"$prefix/venv/bin/python" -m pip install setuptools==84.2.1 wheel==0.48.0 \
  setuptools-scm==10.3.4 cython==3.3.2 numpy==2.5.5 h5py==3.16.0 matplotlib==3.11.2
export CSXCAD_INSTALL_PATH="$prefix" OPENEMS_INSTALL_PATH="$prefix"
export LD_LIBRARY_PATH="$prefix/lib:$prefix/lib64"
"$prefix/venv/bin/python" -m pip install --no-build-isolation --no-deps "$project/CSXCAD/python"
CSXCAD_PYSRC_PATH='git+https://github.com/thliebig/CSXCAD.git@bd2c133392d93251b640da1f8e2367163f00b7f5#subdirectory=python' \
  "$prefix/venv/bin/python" -m pip install --no-build-isolation --no-deps "$project/openEMS/python"
"$prefix/venv/bin/python" -m pip freeze > "$build_root/build-python.txt"
```

`sources.json` dosyasını [`build-openems-linux-pack.py`](../scripts/build-openems-linux-pack.py)
başlığındaki şemaya göre hazırlayın: openEMS, CSXCAD ve fparser girdileri yukarıdaki tam
revizyonları, HTTPS kaynak bağlantılarını, lisans tanımlayıcılarını, gerçek lisans dosyası yollarını
ve kütüphane dosya adı kalıplarını gerektirir. İlgili girdilerin `packages` alanını `openEMS` ve
`CSXCAD` olarak ayarlayın. `libcgal-dev` başlıklarının `libCSXCAD.so*` içine, `libboost1.83-dev`
başlıklarının ise `libCSXCAD.so*` ve `libopenEMS.so*` içine gömüldüğünü bildirin. Paketleyici diğer
Debian kütüphanelerinin ait olduğu paketleri çözümler, kurulu kaynak paketi/sürümü ve telif hakkı
kayıtlarını okur; eksik kaynak veya lisans atfı paketlemeyi durdurur.

```bash
python3 scripts/build-openems-linux-pack.py --prefix "$prefix" --venv "$prefix/venv" \
  --source-manifest "$build_root/sources.json" --out "$build_root/pack"
(cd "$build_root/pack" && sha256sum -c ./*.sha256)
```

Paketleyici derleme yapmaz. glibc dışındaki bağımlılıkları ortak wheel paketinde toplar,
yollarını `$ORIGIN` ile yeniden yazar; wheel/kütüphane özetlerini, kaynak/lisans kayıtlarını,
derleme dağıtımını ve gereken GLIBC sembollerini pakete kaydeder. Mevcut arşivin veya sonuç
kaydının üzerine yazmayı reddeder; başka aday için yeni çıktı dizini kullanın. Bunlar yerel
`cp313-cp313-linux_x86_64` wheel paketleridir; manylinux sertifikası değildir. Sistem paketleri ve
araç zinciri sürümleri derleme girdilerinin parçasıdır; bu adımlar arşivlerin bayt düzeyinde aynı
olacağını garanti etmez.

### İlk prototip çalışma ortamının tarihsel denetimi

2 Aralık'taki ilk yerel denetim, Fairbeam `1073309dc653c842166a4e41a4157af3d9cd6a5b` tabanlı geliştirme
kopyasını ve henüz commit edilmemiş bu Linux değişikliklerini kullandı; etiketlenmiş bir uygulama
derlemesi değildi. Sonuç kayıtları ve günlükler Windows test bilgisayarında
`E:/Fairbeam/previews/linux-desktop-20261202` altında saklanır.

| Kanıt | Kaydedilen sonuç |
| --- | --- |
| Ana sistem | Yalıtılmış Ubuntu 24.04.5 x86_64 WSL; resmi imajın SHA-256 özeti içe aktarmadan önce doğrulandı |
| Yerel kaynaklar | openEMS `12cd91de21548987b835ce21f10fd8421d74da78`, CSXCAD `bd2c133392d93251b640da1f8e2367163f00b7f5`, fparser `4b9c845b449b520c4b8c5f23c74cd04820084f81`; yerel CPU yaması yok |
| Paket | `openems-linux-x86_64-0.37.0rc3.post1.dev11-g12cd91de2.tar.gz`; 33,331,508 bayt; SHA-256 `4e4d88b951648f67300f7e7be79e1191947a113ea3bb44e489da5bc19de49cd9` |
| İçerik | Üç cp313 wheel paketi, 87 paylaşımlı kütüphane; kaydedilen gerekli GLIBC sembollerinin en yüksek sürümü 2.38 |
| Yeni çalışma ortamı | Adında boşluk bulunan boş yol; yönetilen CPython 3.13.15 ve Fairbeam 0.9.0; ilk/ikinci aşamalar ve yalıtılmış içe aktarmalar 0 çıkış koduyla tamamlandı |
| Yüklenen kütüphaneler | CSXCAD/openEMS ve listelenen bağımlılıklar, yerel derleme dizinine ait ortam değişkenleri olmadan yeni sanal ortamın `fairbeam_openems_libs` dizininden yüklendi |

İlk paketleme denemesi Ubuntu'nun `Apache-2` ortak lisans dosyası adı nedeniyle durdu; başarılı
paket sonuç kaydı üretmedi. Bu adın karşılığı tanındıktan sonraki paketleme çalıştırması geçti.
`pack-after-alias-receipt.json` ve `fresh-runtime-receipt.json` bu başarılı aşamaları kaydeder.
Yerel arşiv `--openems-archive` ile sağlandı; o tarihte henüz yayımlanmamış GitHub adresi sınanmadı.
Bu içe aktarma/paket denetimine dayanarak AppImage kurulumu, yerel arayüz, imzalı güncelleme veya
sayısal çözücü sonucu iddia edilmez.

Yayımdan önce paketlenen Ubuntu bağımlılıkları güncellendi: ilk WSL imajında eski Kerberos/SASL
paketleri vardı. Yeniden paketleme ayrı bir arşiv üretti: 33,332,199 bayt, SHA-256
`1d9437f1666f9049878286c00286b9ac3b308acbc27e3067f714e7d80890f9e5`; Linux sabitlemesi artık bu
arşivi gösterir. openEMS/CSXCAD wheel paketleri bayt düzeyinde aynıdır; yerel kütüphane wheel paketi
değişmiştir. Önceki yeni çalışma ortamı sonucu yukarıdaki ilk arşive aittir. 42 Ubuntu kaynak
paketinin ve üç yerel Git revizyonunun tam karşılık gelen kaynakları saklandı; ayrı inceleme
saklanan 140 dosyanın özetini yeniden hesapladı ve 91 arşiv başvurusunu ilgili `.dsc` özetleriyle
karşılaştırdı. Bu kaynak incelemesi çözücü paketini kapsar; AppImage masaüstü bağımlılıklarını kapsamaz.

### Güncellenmiş çalışma ortamı ve yerel AppImage kanıtı

Sonraki çalışma ortamı denetimi, `05e544c2e0ec2d17afaed6777de7ae1501b45e5d` kaynağını ve
yukarıdaki güncellenmiş `1d9437f1…90f9e5` arşivini kullandı. Yalnızca test kopyasındaki yerel paket
adresi, teste ait yerel HTTP uç noktasıyla değiştirildi; sabitlenmiş özetler değişmedi. Paket adresi
2 Aralık tarihinde henüz yayımlanmamıştı.

| Denetim | Kaydedilen sonuç |
| --- | --- |
| Sıfırdan HTTP kurulumu | 8.537 sn; yerel arşiv için tek ve tam GET isteği; arşiv özeti sabitlemeyle eşleşti |
| Kaynaktan yalıtılmış içe aktarmalar | 100 yerel dosya özeti eşleşti; 87 kütüphane yönetilen çalışma ortamından yüklendi; kurulu 92 uygulama dosyası test kaynağıyla eşleşti |
| Yalnızca uygulama yenilemesi | 0.289 sn; ek arşiv GET isteği yok; yerel dosya özetleri değişmedi, eski uygulama dosyası temizlendi ve çalışma klasöründeki deneme dosyası korundu |
| Kaba CPU işlev testi | İki iş parçacığı; 100,842 çözücü hücresi; 7,200 zaman adımı; 13.61 sn çözücü süresi, 16.225 sn toplam süre; `converged=true`, son enerji sınırı −30 dB veya altında |
| Tarihsel tam Python paketi | `05e544c2` üzerinde: 3,191 test, bir başarısızlık ve bir hata. Hallen rank hatası ve sisteme bağımlı Debian usrmerge taklidi sonradan düzeltildi. |
| Odaklı takip testleri | `c300ac0ca25186dc048a99525a70b3563527eede` üzerinde: Windows ve Linux'un her birinde 19 analitik test ve 18 paketleyici testi geçti. |
| Son tam Python testleri | `c300ac0` üzerinde: iki sistemde de 3,193 test, sonuç OK; Windows'ta 27 atlama / 332.386 sn, Linux'ta 65 atlama / 209.462 sn. |
| Son Windows tarayıcı testleri | `c300ac0` üzerinde: 366 adım, sıfır başarısızlık, 762 sn; iki açık çözücü atlaması, günlüğe geçmiş senaryo tekrarı yok. Ek görsel inceleme veya yerel arayüz doğrulaması iddiası yok. |
| Yerel debug AppImage | `c300ac0ca25186dc048a99525a70b3563527eede` kaynağından 70.208 sn içinde derlendi; güncelleyici dosyaları kapalı; imzalama veya yayım yok |
| AppImage kaynak incelemesi | Gerçek dosyadan çıkarılan SquashFS içinde 280 kaynağın tamamı eşleşti; uyuşmazlık yok; HF örnekleri, `analytic.py` ve Linux yükleyicisi dahil |

Kaba koşu, çalışma ortamının kısa işlev denetimidir; sayısal doğrulama değildir. Debug AppImage
derlemesi, sürüm imzalamasını, kurulu yerel arayüz davranışını veya güncellemeleri doğrulamaz.
Yukarıdaki kanıt dizininde `updated-runtime-cohort-receipt.json`, `linux-smoke-receipt.json`,
`linux-tests-receipt.json`, `focused-windows-receipt.json` ve `appimage-debug-build-receipt.json`
kayıtları bulunur.

AppImage; GTK, WebKit ve GStreamer masaüstü kütüphanelerini içerir. 165 normal ELF dosyasından
163'ü 110 Debian paketiyle eşleşti; diğer ikisi Fairbeam ve `AppRun.wrapped` dosyalarıdır. Bu
110 paketten 83'ünün tam paket/sürüm girdisi yönetilen çözücü paketi envanterinde yok. 41 typelib
ve 37 şema dosyasının incelenmesi 18 paket daha ekledi; genişletilmiş döküm toplam 128 paketi
tanımlıyor. Yalnızca kanıt amacıyla saklanan kopyada 101 farklı lisans metni dosyası var; bu
döküm debug derlemesinden sonra eklendi. Sonraki çalışmada 88 tam Debian kaynak sürümü saklandı,
201 arşiv referansı doğrulandı ve 289 kaynak dosyasının hashleri ayrıca kontrol edildi. Üç eski
sürüm resmî Launchpad kayıtlarından alındı; bağımsız GPG doğrulaması iddia edilmiyor.
AppRun, üretilmiş GTK kancası ve dış çalışma ortamının kaynak kimlikleri de asıl dosyalar ve
derleme günlükleriyle eşleştirildi. Günlükler, üst projenin toplu bildiriminde bulunmayan mimalloc
dahil altı statik bağımlılığı tanımlıyor. 3 Aralık tarihli envanter, güncellenen elfutils,
GStreamer ve systemd paketlerini içerir. Linux'a özel bildirimde 128 Ubuntu paketi ve dokuz
yardımcı bileşen için 237 ayrı metin vardır. Her derlemede `scripts/check-linux-appimage.py`,
paketten çıkarılan masaüstü dosyalarını, sembolik bağlantıların hedeflerini, dış çalışma
ortamını ve gömülü kaynakları incelenmiş envanterle ve depodaki dosyalarla karşılaştırır.
Yeniden derlemede Fairbeam yürütülebilir dosyasının değişmesine izin verir ve çalışma
ortamındaki 16 baytlık özet alanını maskeler. Bu denetim, ikili dosyanın bire bir yeniden
üretilebildiğini kanıtlamaz.

## Deneysel masaüstü paketi derleme

`src-tauri/tauri.linux.conf.json`, Linux üzerinde macOS paket hedeflerinin yerine Debian paketini
seçer. Mevcut uygulama kimliğini, sürümünü ve kaynaklarını korur; güncelleyici dosyası üretimini
kapatır. Bu hâlâ imzasız geliştirici paketidir; AppImage güncelleme yolu değildir. Aşağıdaki
tarihsel paket **harici openEMS Python ortamı** kullanmıştır. Güncel derlemeler yeni Linux
yönetilen çalışma ortamı kaynaklarını devralır. Önceki paketle bu kurulum yolu sınanmadı. Ayrı AppImage yolu için `tauri.linux.release.conf.json` kullanın; bu deneysel
Debian yapılandırmasını `tauri.release.conf.json` ile birleştirmeyin.

Ubuntu 24.04 x86_64 üzerinde Rust ve [Tauri Linux gereksinimlerini](https://v2.tauri.app/start/prerequisites/) (WebKitGTK 4.1, GTK 3, OpenSSL, libxdo, Ayatana AppIndicator ve librsvg geliştirme paketleri), ayrıca `pkg-config` ve `patchelf` kurun. Kaynak kopyasında:

```bash
npm ci
npm run check:linux-desktop
npm run check:licenses
npm run desktop:build:linux -- -- --locked
# Inspect the developer package; this does not install it.
dpkg-deb --info src-tauri/target/release/bundle/deb/*.deb
```

Derleme komutu normal ön yüz derlemesini çalıştırır; `.deb` dosyası `src-tauri/target/release/bundle/deb/` dizinine yazılır. `check:linux-desktop` yalnızca yapılandırma sözleşmelerini denetler; Rust derlemez, kabuğu başlatmaz veya paketi doğrulamaz.

`.github/workflows/linux-desktop.yml` içindeki elle başlatılan **Linux desktop build (experimental)** iş akışı Ubuntu 24.04 kullanır, Cargo kilit dosyasıyla derler, paket bilgilerini ve çıkarılan çalıştırılabilir dosya/masaüstü girdisini inceler; Actions dosyasını yedi gün saklar. Depo izni salt okunurdur; push/PR tetikleyicisi, sürüm yüklemesi veya imzalama anahtarı yoktur. openEMS kurmaz, simülasyon çalıştırmaz ve grafik oturumunu sınamaz. Başarılı Actions derlemesi yalnızca paketleme kanıtıdır, masaüstü desteği doğrulaması değildir.

### Kaydedilen paket derlemesi

[Actions çalıştırması 38099239648](https://github.com/ismailakdag/fairbeam/actions/runs/38099239648), 11 Ekim 2026'da başarıyla tamamlandı. İndirilen `.deb` dosyasının özeti, Actions ZIP dosyasından ayrı hesaplandı.

| Kanıt | Sonuç |
| --- | --- |
| Kaynak / çalıştırıcı | `bedfffc0b68adc46fda4a0bcdced60cc77202d83` / Ubuntu 24.04, amd64 |
| Paket | `Fairbeam_0.7.2_amd64.deb`, 12,377,632 bayt |
| Paket SHA-256 | `3BFAFC45C4EB433EF21B7DA4FABBCB5F864978B12B0C28A354051F94214B3C6D` |
| Derleme / bildirimler | Kilitli Cargo release derlemesi, Debian paketleme ve lisans denetimi geçti |
| Çıkarılan paket | `dpkg-deb` mimarisi `amd64`; çalıştırılabilir `usr/bin/fairbeam`; `Exec=fairbeam` içeren tek masaüstü girdisi |
| Linux Rust testi | Bir klasörde gösterme yol testi geçti: yalnız mevcut dosyanın üst dizini tek bir değişmez argüman olarak aktarılır; dosya yöneticisi başlatılmadı |

Dosya adındaki `0.7.2`, paket bilgisidir; `v0.7.2` etiketinin yeni bir yayını değildir: bu kaynak commit'i etiketten daha yenidir. Dosya geliştirici incelemesi için yedi gün saklanır; resmi indirme veya güncelleme hedefi değildir. Bu çalıştırmada paket kurulmadı, arayüzü açılmadı, yönetilen çözücü ortamı kurulmadı ve yerel EM simülasyonu yapılmadı. Belgenin ilerleyen bölümündeki Debian kaynak/çalışma ortamı kanıtı, ayrı bir tarihsel testtir.

Elle masaüstü doğrulaması için önce aşağıdaki kaynak yükleyicisiyle CPU ortamını hazırlayın. Kabuk `~/opt/openEMS/venv/bin/python` yolunu bulabilir; özel bir dizin kullanıyorsanız Python yolunu kurulum ekranından seçin. `FAIRBEAM_PYTHON` masaüstü kabuğunun değil, tarayıcı başlatıcısının ortamını seçer. Geçici çalışma klasöründe açılışı, dosya iletişim kutularını, iptal/çıkış temizliğini ve kaynak bulmayı doğruladıktan sonra kaba çözücü çalıştırmasını deneyin. Bu denetimler bitene kadar mevcut tarayıcı iş akışı, test edilmiş kaynak kod yoludur.


İş akışı ayrıca `scripts/check-linux-package-install.py` denetiminin geçici bir
`ubuntu:24.04` amd64 Docker konteynerinde geçmesini gerektirir. Yerel `.deb` dosyasını bildirdiği
bağımlılıklarla kurar; tanılama araçlarını eklemeden **önce** çözümlenemeyen paylaşımlı kütüphaneleri
denetler, ELF/masaüstü/simge bilgilerini ve paket kaynaklarını doğrular. Ardından paketi kaldırır ve
kendisine ait çalışma klasöründeki deneme dosyasının korunduğunu kontrol eder. Günlük, kaynak
commit'ini, paket SHA-256/boyutunu ve konteyner imaj kimliğini kaydeder; yedi gün saklanır. Betik ana
makinede `apt` çalıştırmaz ve yalnızca kendi konteynerini temizler. Yalnızca güvenilir, yerelde
derlenmiş paketlerle kullanın: paket kurulumu, paketin bakım betiklerini konteynerde çalıştırır.
Başarı; arayüz açılışını, gerçek kullanıcı çalışma klasörünü, openEMS'yi, yönetilen çalışma ortamı
kurulumunu veya güncellemeleri doğrulamaz. Bu denetimin eklenmesi başarılı kurulum sonucu anlamına
gelmez; böyle bir sonuç belirtmeden önce başarılı iş akışı kaydını kanıt olarak saklayın.

Masaüstü Rust bildirimleri Linux x64 bağımlılık ağacını da kapsar; iş akışı yüklemeden önce bunları
denetler. Bu Debian paketi dağıtımın yönettiği GTK/WebKit kütüphanelerine bağımlıdır; tarihsel
harici çözücü ortamı kullanıcı tarafından yönetilir. Ayrı AppImage, yerel masaüstü kütüphanelerini
içerir ve yayımdan önce kendi tam lisans/kaynak envanterini gerektirir. “Klasörde göster”,
`xdg-open` ile dosyanın bulunduğu dizini açar; dosyayı seçmez. Debian paketi `xdg-utils`
bağımlılığını içerir. Bu davranışı hedef grafik masaüstünde ayrıca doğrulayın;
kaynak/yol testleri dosya yöneticisi entegrasyonunun kanıtı değildir.

## Gereksinimler

Kalan bölümler ayrı kaynak kod/tarayıcı iş akışını açıklar. Buradaki derleyici ve Python
gereksinimleri, yukarıdaki yönetilen ilk açılış yükleyicisi için geçerli değildir.

- C/C++ derleyicisi ve geliştirme kütüphaneleri bulunan Linux (Debian 13 x86_64 test edilmiştir)
- Geliştirme başlıkları ve `venv` içeren Python 3.10+; Python 3.12.14 test edilmiştir
- Görüntüleyici ve depo denetimleri için Node.js 22.12.0+ ve npm; Node 24.19.0/npm 11.9.0 test edilmiştir
- Git, CMake, make; resmi GitHub kaynaklarına ve Python/npm paket kayıtlarına ağ erişimi
- Görüntüleyici için WebGL destekli modern bir tarayıcı

Debian/Ubuntu'da şu sistem paketi komutlarını gözden geçirip kendiniz çalıştırın:

```bash
sudo apt-get update
sudo apt-get install build-essential git cmake pkg-config python3-dev python3-venv \
  libhdf5-dev libtinyxml-dev libboost-all-dev libcgal-dev libvtk9-dev
```

Yükleyici hiçbir zaman `sudo`, `apt` veya üst projenin sistem paketi yükleyicisini çağırmaz. VTK paketi ek bağımlılıklar getirebilir; bu kurulum Qt/AppCSXCAD derlemez. Diğer Linux dağıtımlarında eşdeğer geliştirme paketleri gerekir; [üst proje gereksinimlerine](https://docs.openems.de/en/latest/install/requirements.html) bakın.

## Kurulum ve başlatma

Depo kökünden:

```bash
# Native CPU libraries and Python bindings, then this checkout's fairbeam package
scripts/install-openems-linux.sh

# Built viewer
npm ci
npm run build

# Viewer and Python API together; opens the local browser on an available port
scripts/run-linux.sh
```

Başlatıcı mevcut `fairbeam app` komutunu kullanır, `127.0.0.1` adresine bağlanır ve sunucuyu ön planda tutar. Ctrl+C ile durdurun. Ön yüzü düzenledikten sonra `npm run build` komutunu yeniden çalıştırın. Python bu kaynak kopyasından düzenlenebilir olarak kurulduğundan Python değişiklikleri yeniden kurulum gerektirmez.

Ekransız bir sistem veya sabit port için:

```bash
scripts/run-linux.sh --no-browser --port 5320
# Open http://127.0.0.1:5320 on the same machine
scripts/run-linux.sh --help
```

`--models`, `--projects`, `--jobs`, `--sim-root` ve `--ui` dahil tüm argümanlar `fairbeam app` komutuna aktarılır. Varsayılan model/proje dizinleri bu kaynak kopyasındadır; ham çözücü çıktısı ve iş geçmişi onun `.sim` dizinini kullanır. Ayrıntılar için [RUN-SERVER.md](RUN-SERVER.md) belgesine bakın. Sunucu Python modellerinizi hesabınızın yetkileriyle çalıştırır; bir Python korumalı ortamı değildir.

### Özel yollar ve mevcut kurulum

```bash
PREFIX="$HOME/opt/fairbeam Linux" SRC="$HOME/opt/openems Linux sources" JOBS=2 \
  scripts/install-openems-linux.sh
PREFIX="$HOME/opt/fairbeam Linux" scripts/run-linux.sh

# Or select an existing interpreter with working openEMS, CSXCAD and fairbeam imports
PREFIX="/path/to/openEMS" FAIRBEAM_PYTHON="/path/to/venv/bin/python" \
  scripts/run-linux.sh --no-browser
```

Yükleyici ayarları:

- `PREFIX`: yerel kütüphaneler ve `venv/`; varsayılan `~/opt/openEMS`
- `SRC`: önbelleğe alınan üst proje kaynak kopyası ve derleme dizinleri; varsayılan `~/opt/openems-src-linux`
- `PYTHON`: yeni sanal ortam oluştururken kullanılan yorumlayıcı; varsayılan `python3`
- `JOBS`: yerel derleme paralelliği; varsayılan 2, belleği az sistemlerde 1 kullanabilirsiniz
- `CC`/`CXX`: derleyiciler; varsayılan `gcc`/`g++`

İçe aktarılabilen mevcut bir `PREFIX/venv`, openEMS/CSXCAD yeniden derlenmeden veya yükseltilmeden kullanılır. Normal yükleyici çalıştırması yine de Fairbeam'i mevcut kaynak kopyasından kurar. Geçersiz bir sanal ortam, yerel dosyalar yazılmadan önce reddedilir. Sanal ortam geçerliyse ancak yerel bağlayıcılar içe aktarılamıyorsa yükleyici yerel bileşenleri yeniden derler ve kurulu dosyalarının üzerine yazabilir; eski kurulumu korumak için yeni `PREFIX` ve `SRC` seçin.

Farklı bir üst proje revizyonundaki kaynak kopyası, izlenen değişiklikler içeren kopya veya başka kurulum dizinine ait CMake önbelleği değiştirilmeden bırakılır ve reddedilir; başka bir `SRC` seçin. Farklı kurulum dizinleri arasında derleme önbelleği kullanmak eski kütüphane yollarını koruyabilir. Temiz yeniden derleme için hem yeni `PREFIX` hem yeni `SRC` seçin.

Yükleyici fparser, CSXCAD ve openEMS'i ayrı ayrı, ardından Python bağlayıcılarını derler. Yeni derlemeler aşağıda sabitlenmiş üst proje revizyonlarını kullanır; Python bağımlılıkları yapılandırılmış pip kaynağından gelir ve sürümleri kilitli değildir. Her iki betik de mevcut değeri koruyarak `PREFIX/lib` ve `PREFIX/lib64` yollarını `LD_LIBRARY_PATH` değişkenine ekler. Python CLI'yi özel bir yerel kurulum diziniyle doğrudan çalıştırırken içe aktarma paylaşımlı kütüphaneleri bulamazsa aynı kütüphane yolunu kullanın.

## Asgari doğrulama

İlk denetim salt okunurdur; indirme, kurulum veya simülasyon yapmaz ve sunucu başlatmaz:

```bash
scripts/install-openems-linux.sh --check

# Set PREFIX here if the installation is not in the default directory
export PREFIX="${PREFIX:-$HOME/opt/openEMS}"
export LD_LIBRARY_PATH="$PREFIX/lib:$PREFIX/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
# The suite expects the default mesh limit, not a user-provided override
env -u FAIRBEAM_MAX_CELLS "$PREFIX/venv/bin/python" -m unittest discover -s python/tests -q

# One small CPU simulation; writes only into a fresh temporary folder
smoke_dir="$(mktemp -d)"
"$PREFIX/venv/bin/python" -m fairbeam run python/models/dipole.py \
  --set mesh_div=10 --points 101 --end-db=-30 --threads 2 --engine cpu \
  --name linux-smoke --out "$smoke_dir/projects" --sim-root "$smoke_dir/sim"
printf 'Smoke results: %s\n' "$smoke_dir"
```

Simülasyonları birer birer çalıştırın. Bilerek kaba seçilen bu dipol, çalışma ortamının kısa işlev testidir; mesh yakınsaması sağlanmış bir doğruluk karşılaştırması değildir. Deponun ön yüz denetimleri [FROM-SOURCE.md](FROM-SOURCE.md#tests) belgesinde açıklanır.

## Test edilen yapılandırma ve sınırlar

30 Eylül 2026'da Fairbeam kaynak commit'i `d3de9af23b6d8c31295387b346e395d46707d6e6` ve aşağıdaki resmi üst proje kaynaklarıyla test edilmiştir:

| Bileşen | Test edilen revizyon/sürüm |
| --- | --- |
| Linux | Debian GNU/Linux 13 (trixie), x86_64 |
| Python | 3.12.14 |
| Derleyici / CMake | GCC/G++ 14.2.0 / CMake 3.31.6 |
| openEMS-Project | `9f5cdd4d71cae312633ab0b2c1db64867f8c782b` |
| openEMS | `5b1ecb1244e6bd192d83efdf2bc84e5f83c96047` (`v0.37.0-rc3-16-g5b1ecb1`) |
| CSXCAD | `bd2c133392d93251b640da1f8e2367163f00b7f5` (`v0.7.0-rc3-1-gbd2c133`) |
| fparser | `4b9c845b449b520c4b8c5f23c74cd04820084f81` |
| Yerel bağımlılıklar | Boost 1.83, HDF5 1.14.5, VTK 9.3.0, TinyXML 2.6.2, CGAL 6.0.1 |
| Python bağımlılıkları | NumPy 2.5.3, h5py 3.16.0, Cython 3.3.0, setuptools 84.0.0 |
| Ön yüz araçları | Node 24.19.0, npm 11.9.0 |

Testte sistem paketleri kullanılmamıştır: Debian geliştirme/çalışma ortamı paketleri yerel bir dizine çıkarılmış, yolları `CMAKE_PREFIX_PATH`, yalnızca teste özgü `CMAKE_TOOLCHAIN_FILE`, derleyici bayrakları ve `LD_LIBRARY_PATH` üzerinden sağlanmıştır. Son yükleyici, başlangıçta boş olan ve adlarında boşluk bulunan kaynak ve çalışma ortamı dizinlerinde uçtan uca derlemeyi 177,4 saniyede tamamlamıştır. Bu süre; sabitlenmiş üst proje kaynaklarını klonlamayı, üç yerel kütüphaneyi ve iki Python bağlayıcısını derlemeyi, sanal ortam oluşturmayı, Fairbeam'i kurmayı ve içe aktarmaları kontrol etmeyi içerir. Başka bir sistemde olağan apt kurulumuyla oluşan bağımlılık yerleşimi ayrıca test edilmemiştir.

Yükleyicinin mevcut kurulumu yeniden kullanma yolu da, eksik `pip` paketinin sanal ortama ait `ensurepip` ile kurulması dahil, geçmiştir. Beş regresyon testi, salt okunur denetimleri ve geçersiz sanal ortamların ya da başka kurulum dizinine ait derleme önbelleklerinin yerel dosyalar yazılmadan reddedilmesini doğrular. Göreli sanal ortam yorumlayıcısı dahil başlatıcının yol/argüman işlemesi geçmiştir. Başlatıcı derlenmiş görüntüleyiciyi sunmuş, yerel sağlık/API denetimlerine yanıt vermiş ve düzgün kapanmıştır.

100,842 hücreli CPU dipol kısa işlev testi, iki iş parçacığıyla 7,200 zaman adımından sonra yakınsamıştır. Duvar saati süresi 13,8 saniye, en yüksek süreç RSS belleği yaklaşık 101 MiB; 2,4 GHz'de S11 yaklaşık −37,6 dB, en yüksek yönlülük 2,19 dBi ve ışıma verimliliği %98,17 olmuştur. Bu değerler yalnızca o çalıştırmayı tanımlar; performans garantisi değildir.

Son yeni kurulan çalışma ortamı aynı testi 14,9 saniyede tekrarlamış, 7,200 zaman adımında yakınsamış ve ilk S11/empedans dizileriyle `1e-8` bağıl ve `1e-10` mutlak tolerans içinde eşleşmiştir. Başlatıcısı sağlık, arayüz dosyası ve sonuç paketi HTTP denetimlerinden de geçmiş ve düzgün kapanmıştır.

`npm run build` (TypeScript denetimi dahil), `npm run check:designer` ve `npm run check:exports` geçmiştir. Derleme, ana kod parçasının boyutu ve statik/dinamik içe aktarmaların birlikte kullanılması hakkında uyarılar vermiştir.

Doğrudan içe aktarmalar ve geometri dışa aktarımı da geçmiştir. Varsayılan mesh sınırıyla tam Python test paketi 146,3 saniyede 799 testi tamamlamıştır: 778 başarılı, 20 atlandı, bir başarısız. Analitik dipol testi `DipoleTest.test_moment_method_reference`, beklenen 2,42–2,47 GHz aralığının dışında, yaklaşık 2,53 GHz'de rezonans öngörmektedir; MoM matrisi sayısal olarak tam ranklı değildir (2,44 GHz'de 100 üzerinden 99). Bu hata tarihsel kaynak sürümünde çözülmemişti. Sonraki Hallen düzeltmesi ve tam Windows/Linux testleri yukarıda kayıtlıdır; önceki çalıştırmanın sonucunu değiştirmez.

Elle çalıştırılan tarayıcı test düzeneği ve `npm run check:scenarios -- --skip-run` bu yapılandırmada tarayıcı başlatamamıştır; dolayısıyla uygulama tarayıcı doğrulamaları, grafik etkileşim veya WebGL çizimi için başarılı sonuç iddiası yoktur. 30 Eylül kaynak çalıştırmasında yerel Tauri paketlemesi test edilmemiştir; yukarıdaki daha sonraki Ubuntu CI paketleme kanıtı ayrıdır. GPU hızlandırması, kurulu masaüstü davranışı, diğer Linux dağıtımları/mimarileri ve resmî Linux sürüm dağıtımı o testin kapsamı dışındaydı.
