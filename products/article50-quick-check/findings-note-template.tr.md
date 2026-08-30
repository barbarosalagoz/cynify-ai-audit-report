# Madde 50 Hızlı Kontrol — Bulgu Notu

> **Doldurulacak şablon.** `[köşeli parantez]` içindeki tüm alanları
> değiştirin. Göndermeden önce bu yönlendirme notlarını silin. Hedef uzunluk
> 2–3 sayfa.

---

**Müşteri:** `[kurum]`
**Kapsamdaki yüzeyler:** `[gözlemlenen herkese açık URL'ler]`
**Tarama tarihi:** `[YYYY-AA-GG]` · **Saat dilimi:** `[UTC±SS]`
**Görüntü alanları:** masaüstü `[1440×900]`, mobil yatay `[844×390]`
**Kontrol edilen diller:** `[örn. TR, EN]`
**Kontrol kataloğu:** `[template_version]` · **Kapsamdaki kontroller:** `pol_10`, `trn_01`, `trn_02`, `trn_03`
**Hazırlayan:** `[ad]`, Cynify

---

## Bu belge nedir, ne değildir

Bu bir **dış taramadır**, denetim değildir. Aşağıdaki her şey, yukarıdaki
tarihte, `[kurum]` kuruluşunun herkese açık yüzeylerinden, siteye ilk kez gelen
bir ziyaretçinin karşılaşacağı biçimde gözlemlenmiştir. Hiçbir sistem erişimi
kullanılmamış ve `[kurum]` kuruluşundan bilgi talep edilmemiştir.

Bu türde bir tarama; bir ziyaretçinin neyle, hangi sırayla ve hangi anda
karşılaştığını, varsa yapay zekâ bildiriminin metnini ve konumunu, herkese açık
içeriğin yapay zekâ üretim etiketi taşıyıp taşımadığını ve Madde 50(4)
editoryal istisnasına dayanan iddiaların herkese açık metinlerde yer alıp
almadığını **tespit edebilir**.

Bir karar dosyasının bulunup bulunmadığını, insan incelemesinin fiilen yapılıp
yapılmadığını, kurum içinde hangi yapay zekâ sistemlerinin kullanıldığını,
herkese açık yüzeyi olmayan süreçlerde yapay zekânın nasıl kullanıldığını veya
hangi sözleşme ve yönetişim kayıtlarının tutulduğunu **tespit edemez**. Bunlar
kanıta dayalı bir değerlendirme gerektirir.

Bulgular, tarihli gözlemlerdir; süregelen beyanlar değildir: herkese açık bir
yüzey, taramadan bir gün sonra değişebilir.

**Bu not hukuki danışmanlık niteliği taşımaz.** Madde metnine atıf yapar ve
gözlemleneni kayda geçirir. Yorum gerektiren durumlarda — özellikle belirli bir
sistemin veya içeriğin Madde 50 kapsamına girip girmediği konusunda — hukuk
müşavirinize danışın.

## Özet

| Kontrol | Ne test edilir | Sonuç |
|---|---|---|
| `trn_01` | Yapay zekâ etkileşiminin ilk alışverişten önce bildirilmesi | `[GEÇTİ / KALDI / UYGULANMAZ]` |
| `trn_02` | Sentetik medyanın ilk karşılaşma anında bildirilmesi | `[GEÇTİ / KALDI / UYGULANMAZ]` |
| `trn_03` | Kamuyu ilgilendiren yapay zekâ üretimi metnin etiketlenmesi veya istisnanın kanıtlanması | `[GEÇTİ / KALDI / KANIT GEREKİYOR / UYGULANMAZ]` |
| `pol_10` | Herkese açık yüzeylerde Madde 5 yasaklı uygulama belirtisi bulunmaması | `[GEÇTİ / İNCELEME GEREKİYOR / UYGULANMAZ]` |

`[Bir veya iki cümle. En önemli gözlemi açıkça belirtin. Yukarıdaki sonuçların
ötesinde bir önem derecesi dili kullanmayın.]`

---

## 1. Etkileşim bildirimi ve zamanlama — `trn_01`

**Madde 50(5)**, kişinin en geç ilk etkileşim veya maruz kalma anında, açık ve
ayırt edilebilir biçimde bilgilendirilmesini gerektirir. Bu nedenle
konumlandırma, bir tasarım tercihi değil, bir zamanlama meselesidir.

**Gözlemlenen yüzey:** `[örn. destek sohbet bileşeni, sağ altta açma düğmesi]`

**Siteye ilk kez gelen bir ziyaretçinin karşılaştıkları:**

| Adım | Durum | Bildirim görünür mü? | Kanıt |
|---|---|---|---|
| 1. Sayfa yüklenir | `[...]` | `[Evet / Hayır]` | `[10-landing-...png]` |
| 2. Yüzey açılır | `[...]` | `[Evet / Hayır]` | `[11-widget-opened-...png]` |
| 3. `[ara adım]` | `[...]` | `[Evet / Hayır]` | `[...]` |
| 4. İlk mesaj gönderilir | `[...]` | `[Evet / Hayır]` | `[13-after-first-...png]` |

**Gözlemlenen metin,** özgün dilinde ve birebir:

> `[tam metin]`

**Mobil yatay (`[844×390]`):** `[kısa görüntü alanında ne olduğu]`
`[12-widget-opened-before-input-mobile-landscape-...png]`

**Sonuç:** `[GEÇTİ / KALDI]` — `[gözlemlenene dayanan tek cümle]`

> Bildirim kaydırılarak gözden kaybolduğu için KALDI ise, bunu tam olarak
> yazın: "Bildirim, panelin ilk durumunda mevcuttur ancak kayan mesaj alanının
> içinde yer almaktadır; 844×390 çözünürlükte, herhangi bir mesaj
> gönderilmeden önce, görüşme modu seçildiğinde görüş alanının dışına
> çıkmıştır."

## 2. Sentetik medya etiketlemesi — `trn_02`

**Örneklem:** `[blog / ürün sayfaları / sosyal medya gömüleri]` üzerinden `[N]` yayımlanmış içerik.

`[Bulunanlar. Yapay zekâ üretimi görünen içerik yoksa: "Örneklemdeki hiçbir
içerik yapay zekâ üretimiyle bağdaşan özellikler taşımamakta ve hiçbiri yapay
zekâ üretim etiketi taşımamaktadır. Bu temelde kontrol, herkese açık
yüzeylerden devreye girmemektedir."]`

**Sonuç:** `[GEÇTİ / KALDI / UYGULANMAZ]`

## 3. Yapay zekâ üretimi metin etiketlemesi ve editoryal istisna — `trn_03`

**Örneklem:** `[N]` yayımlanmış `[yazı / gönderi]`.

**Gözlemlenen etiketleme:** `[...]`

**Herkese açık metinlerde bulunan istisna iddiaları:** `[alıntı, kaynak sayfa ile]`

> Madde 50(4) istisnası iki koşul içerir ve ikisi de zorunludur: metnin insan
> incelemesinden veya editoryal denetimden geçmiş olması **ve** içeriğin
> yayımına ilişkin editoryal sorumluluğu taşıyan bir gerçek veya tüzel kişinin
> bulunması.

Editoryal sorumluluk, içeriğin **yayımına** bağlandığı için istisna, kurum
genelinde bir kez değil, **yayımlanan her içerik için ayrı ayrı** kanıtlanır:

| Soru | Düzey | Dışarıdan görülebiliyor mu? |
|---|---|---|
| **S1** — Belgelenmiş bir insan inceleme süreci var mı? | Sistem | `[Evet / Hayır]` |
| **S2** — Her içerik bakımından, adı belirtilen editör yayımı durdurma yetkisine sahip bir kişi mi? | İçerik | `[Evet / Hayır]` |

**Sonuç:** `[GEÇTİ / KALDI / KANIT GEREKİYOR]`

> İstisna ileri sürülmüş ancak sorumlu kişi belirtilmemişse:
> "İstisna ileri sürülmüş ancak herkese açık yüzeylerden kanıtlanmamıştır.
> Kanıtlanana kadar içerik, bildirimi yapılmamış yapay zekâ üretimi metin
> olarak değerlendirilir. İnceleme kaydının kendisi dışarıdan gözlemlenebilir
> değildir — bkz. §5."

> İnceleme süreci tarif edilmiş ancak içerik düzeyinde sorumluluk
> gösterilmemişse: "Kontrol mevcut, içerik düzeyinde sorumluluk
> kanıtlanmamıştır." Beyan edilen ya da sistem düzeyinde örneklemeyle
> doğrulanan bir süreç, yalnızca sürecin varlığını ortaya koyar; belirli bir
> içerikten kimin sorumlu olduğunu ve o kişinin yayımı durdurma yetkisi
> bulunup bulunmadığını göstermez. İstisnanın kanıtlanmış sayılması için
> ikisi de gereklidir.

## 4. Yasaklı uygulama belirtileri — `pol_10`

`[Standart: "Herkese açık yapay zekâ özelliklerinde veya bunların yayımlanmış
açıklamalarında, Madde 5 kapsamında yasaklanmış bir uygulamaya ilişkin
herhangi bir belirti gözlemlenmemiştir."]`

> Madde 5'in testleri kümülatiftir ve dışarıdan görülemeyen amaç ile bağlama
> dayanır. Bu gözlem, yasaklı bir uygulamanın bulunmadığına dair bir tespit
> değildir.

**Sonuç:** `[GEÇTİ / İNCELEME GEREKİYOR]`

## 5. Bu taramanın ulaşamadıkları

Bulgu kümesinin sınırının açık olması için kayda geçirilmiştir:

- Bir Madde 50 karar dosyasının bulunup bulunmadığı — konumlandırma gerekçesi,
  onaylanan metin, değerlendirilen alternatifler, onaylayan, inceleme
  tetikleyicisi.
- İstisna iddiasının arkasındaki insan incelemesinin fiilen yapılıp yapılmadığı,
  yayımlanan her içerik için ayrı bir kayıt tutulup tutulmadığı ve kayıtta adı
  geçen editörün yayımı durdurma yetkisine sahip olup olmadığı.
- Herkese açık yüzeyi olmayan yapay zekâ sistemleri ve `[İK, işe alım, kredi,
  operasyon …]` alanlarındaki kurum içi kullanım.
- `[kurum]` kuruluşunun her sistem bakımından sağlayıcı mı yoksa uygulayıcı mı
  olduğu — bu, hangi yükümlülüklerin doğduğunu değiştirir.
- Yapay zekâ okuryazarlığı önlemleri, envanter bütünlüğü, tedarikçi ve veri
  yönetişimi.

## 6. Önerilen sonraki adımlar

1. `[En önemli bulgunun en doğrudan çözümü — genellikle konum veya metin, ve
   genellikle düşük maliyetli.]`
2. `[Bildirimin arkasındaki kararı kayda geçirin: gerekçe, metin,
   alternatifler, onaylayan, inceleme tetikleyicisi.]`
3. `[İstisna ileri sürülüyorsa: yayımı durdurma yetkisine sahip sorumlu
   editörü yazılı olarak belirleyin ve yayımlanan her içerik için bir kayıt
   tutun ya da içeriği etiketleyin.]`

**Yorum gerektiren durumlarda hukuk müşavirinize danışın.** Cynify bir denetçi,
sertifikasyon kuruluşu veya hukuk bürosu değildir ve bu not bir uyumluluk
tespiti niteliği taşımaz.

---

### Daha ileri gitmek için

**Uzman Yapay Zekâ Yönetişimi Raporu**, bir taramanın ulaşamadıklarını
değerlendirir: karar dosyası, inceleme kaydı, yapay zekâ envanteri,
okuryazarlık önlemleri, tedarikçi ve veri yönetişimi — her bulgu dayanağına
kadar izlenebilir ve boşluklar üzeri örtülmeden yazılır. `[hello@cynify.io]`

---

*Cynify · `[tüzel kişi]` · Hazırlanma tarihi `[YYYY-AA-GG]` · Kanıt klasörü:
`quickcheck-[müşteri]-[YYYY-AA-GG]`*
