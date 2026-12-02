# Otro Chaco — Instagram automático

Repositorio independiente, exclusivo de https://otrochaco.pages.dev y @otrochacodiariodigital.

1. Subir todos los archivos, incluida `.github/workflows/instagram.yml`, a la raíz de `otro-chaco-instagram`. No subir el ZIP sin descomprimir.
2. Settings → Secrets and variables → Actions → Secrets: `META_PAGE_TOKEN` y `META_IG_ID`.
3. Actions → Otro Chaco Instagram → Run workflow → `verify`. Comprueba que el token y el ID correspondan al usuario exacto; no publica.
4. Run workflow → `preview`: descarga el artefacto de placas con una noticia del portal. No publica.
5. Una vez verificada la cuenta y el diseño, Settings → Secrets and variables → Actions → Variables → New repository variable: `IG_ENABLED` = `true`.
6. Run workflow → `publish`: la primera ejecución fija la fecha de inicio, sin publicar las noticias anteriores. Las siguientes ejecuciones procesan hasta dos noticias nuevas por vez, máximo 24 en 24 horas, con cron cada 30 minutos. El horario de GitHub puede sufrir demoras.

Desactivar: cambiar `IG_ENABLED` a `false`. No borrar `state.json` (registro para evitar duplicados). Las imágenes JPEG se guardan en `media/` en el repositorio público para que Meta pueda descargarlas. No se guardan credenciales en el repositorio. Las fotos no utilizables generan una placa de texto. Las noticias cuya marca `sensitive` sea verdadera también generan una placa de texto. El diseño se adapta al largo del título y la bajada; textos excesivos se abrevian con puntos suspensivos. Las fuentes se conservan en la descripción si la noticia permite mostrarlas. Los fallos de publicación inciertos requieren revisión manual para prevenir duplicados.

La API de Meta se verifica contra los dos hosts oficiales, con comprobación del nombre de usuario. La ejecución real requiere credenciales válidas y permisos de publicación. No se ha realizado una publicación de prueba.
