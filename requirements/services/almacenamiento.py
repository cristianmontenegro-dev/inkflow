"""Servicio de almacenamiento de imágenes en Cloudinary."""
import os
import cloudinary
import cloudinary.uploader

EXTENSIONES_PERMITIDAS = {"png", "jpg", "jpeg", "webp"}


def configurar_cloudinary(app=None) -> None:
    cfg = app.config if app else os.environ
    cloudinary.config(
        cloud_name=cfg.get("CLOUDINARY_CLOUD_NAME") or os.environ.get("CLOUDINARY_CLOUD_NAME"),
        api_key=cfg.get("CLOUDINARY_API_KEY") or os.environ.get("CLOUDINARY_API_KEY"),
        api_secret=cfg.get("CLOUDINARY_API_SECRET") or os.environ.get("CLOUDINARY_API_SECRET"),
        secure=True,
    )


def extension_valida(nombre_archivo: str | None) -> bool:
    if not nombre_archivo or "." not in nombre_archivo:
        return False
    ext = nombre_archivo.rsplit(".", 1)[1].lower()
    return ext in EXTENSIONES_PERMITIDAS


def subir_imagen_flash(archivo) -> str:
    if not extension_valida(getattr(archivo, "filename", "")):
        raise ValueError("Formato no permitido. Usa PNG, JPG, JPEG o WEBP.")
    resultado = cloudinary.uploader.upload(archivo)
    return resultado["secure_url"]
