from pathlib import Path
from dataclasses import dataclass
from pdf2image import convert_from_path
import easyocr
import numpy as np
import re
import json
from PIL import Image
from datetime import datetime


@dataclass
class DatosFactura:
    """Clase para almacenar los datos extraídos de una factura."""
    numero_albaran: str = ""
    fecha: str = ""
    cliente: str = ""
    pagina_origen: int = 0

    def generar_nombre_archivo(self) -> str:
        """Genera un nombre de archivo: numeroalbaran_codigocliente_fecha.pdf"""
        if self.numero_albaran and self.cliente and self.fecha:
            return f"{self.numero_albaran}_{self.cliente}_{self.fecha}"
        elif self.numero_albaran:
            return f"{self.numero_albaran}_sincliente_sinfecha"
        else:
            return f"factura_pagina_{self.pagina_origen}"


class GestorFacturas:
    """Clase principal para gestionar el procesamiento de facturas PDF escaneadas."""

    def __init__(self,
                 carpeta_entrada: str = "data/input-facturas",
                 carpeta_salida: str = "data/output-facturas",
                 idiomas: list = None,
                 usar_gpu: bool = False):
        """
        Inicializa el gestor de facturas.

        Args:
            carpeta_entrada: Carpeta donde están los PDFs a procesar
            carpeta_salida: Carpeta donde se guardarán las facturas individuales
            idiomas: Lista de idiomas para OCR (por defecto español e inglés)
            usar_gpu: Si usar GPU para el OCR (requiere CUDA)
        """
        self.carpeta_entrada = Path(carpeta_entrada)
        self.carpeta_salida = Path(carpeta_salida)
        self.idiomas = idiomas or ['es', 'en']
        self.usar_gpu = usar_gpu

        ruta_local = Path(__file__).parent / "poppler-25.12.0" / "Library" / "bin"

        # Usar None permite que pdf2image busque en el PATH de Linux (instalado por apt-get)
        self.poppler_path = str(ruta_local) if ruta_local.exists() else None

        # Crear carpeta de salida si no existe
        self.carpeta_salida.mkdir(parents=True, exist_ok=True)

        # Inicializar EasyOCR
        print("Inicializando EasyOCR...")
        self.reader = easyocr.Reader(self.idiomas, gpu=self.usar_gpu)
        print("EasyOCR inicializado correctamente.\n")

    def extraer_texto_ocr(self, imagen: Image.Image) -> str:
        """
        Extrae texto de una imagen usando EasyOCR.

        Args:
            imagen: Imagen PIL a procesar

        Returns:
            Texto extraído de la imagen
        """
        imagen_np = np.array(imagen)
        resultado = self.reader.readtext(imagen_np, detail=0)
        return "\n".join(resultado)

    def extraer_datos_factura(self, texto: str, numero_pagina: int) -> DatosFactura:
        """
        Extrae los datos estructurados de una factura usando expresiones regulares.

        Args:
            texto: Texto extraído por OCR
            numero_pagina: Número de página en el PDF original

        Returns:
            Objeto DatosFactura con los datos extraídos
        """
        datos = DatosFactura(pagina_origen=numero_pagina)

        # Normalizar texto: reemplazar saltos de línea por espacios
        texto_normalizado = " ".join(texto.split())

        # 1. Extraer NÚMERO DE ALBARÁN
        # Patrón: "No Albarán" o "Tipo/ Serie / No Albarán" seguido de "AC B25 0100011391"
        # Captura el número largo de al menos 8 dígitos
        match_albaran = re.search(r"No\s*Albar[áa]n.*?(\d{8,})", texto_normalizado, re.IGNORECASE)
        if match_albaran:
            datos.numero_albaran = match_albaran.group(1)

        # 2. Extraer FECHA
        # Patrón: formato dd/mm/yyyy que aparece después del número de albarán
        match_fecha = re.search(r"(\d{2}/\d{2}/\d{4})", texto_normalizado)
        if match_fecha:
            datos.fecha = match_fecha.group(1).replace('/', '-')

        # 3. Extraer CÓDIGO DE CLIENTE
        # Patrón: "Dirección de Envío del Cliente" seguido del código numérico
        match_cliente = re.search(
            r"Direcci[oó]n\s+de\s+Env[ií]o\s+del\s+Cliente\s+(\d+)",
            texto_normalizado,
            re.IGNORECASE
        )
        if match_cliente:
            datos.cliente = match_cliente.group(1)

        return datos


    def guardar_pagina_como_pdf(self, imagen: Image.Image, datos: DatosFactura) -> Path:
        """
        Guarda una página como PDF individual.

        Args:
            imagen: Imagen PIL de la página
            datos: Datos extraídos de la factura

        Returns:
            Ruta del archivo PDF guardado
        """
        nombre_archivo = datos.generar_nombre_archivo() + ".pdf"
        ruta_pdf = self.carpeta_salida / nombre_archivo

        # Convertir a RGB si es necesario (para guardar como PDF)
        if imagen.mode != 'RGB':
            imagen = imagen.convert('RGB')

        # Guardar como PDF
        imagen.save(ruta_pdf, 'PDF', resolution=100.0)


        return ruta_pdf

    def procesar_pdf(self, nombre_archivo: str) -> list[DatosFactura]:
        """
        Procesa un PDF maestro y extrae cada página como factura individual.

        Args:
            nombre_archivo: Nombre del archivo PDF a procesar

        Returns:
            Lista de DatosFactura con la información de cada factura
        """
        ruta_pdf = self.carpeta_entrada / nombre_archivo

        if not ruta_pdf.exists():
            print(f"Error: El archivo {ruta_pdf} no existe.")
            return []

        print(f"Archivo encontrado: {ruta_pdf}")
        print("Procesando PDF escaneado con OCR...")
        print("-" * 60)

        # Convertir PDF a imágenes
        paginas = convert_from_path(ruta_pdf, poppler_path=self.poppler_path)

        facturas_procesadas = []

        for i, pagina in enumerate(paginas, 1):
            print(f"\n{'='*60}")
            print(f"Procesando página {i} de {len(paginas)}...")
            print(f"{'='*60}")

            # Extraer texto con OCR
            texto = self.extraer_texto_ocr(pagina)
            print(f"\nTexto extraído:\n{'-'*40}")
            print(texto[:500] + "..." if len(texto) > 500 else texto)

            # Extraer datos estructurados
            datos = self.extraer_datos_factura(texto, i)

            print(f"\n{'*'*40}")
            print("Datos extraídos:")
            print(f"  - Número de albarán: {datos.numero_albaran or 'No encontrado'}")
            print(f"  - Fecha: {datos.fecha or 'No encontrada'}")
            print(f"  - Cliente: {datos.cliente or 'No encontrado'}")
            print(f"{'*'*40}")

            # Guardar página como PDF individual
            ruta_guardada = self.guardar_pagina_como_pdf(pagina, datos)
            print(f"\n✓ PDF guardado: {ruta_guardada.name}")

            facturas_procesadas.append(datos)

        print(f"\n{'='*60}")
        print(f"RESUMEN: {len(facturas_procesadas)} facturas procesadas")
        print(f"Archivos guardados en: {self.carpeta_salida}")
        print(f"{'='*60}")

        # Guardar índice general de todas las facturas
        self._guardar_indice(facturas_procesadas)

        return facturas_procesadas

    def _guardar_indice(self, facturas_nuevas: list[DatosFactura]):
        """Guarda/actualiza el índice JSON con todas las facturas (nuevas + existentes)."""
        ruta_indice = self.carpeta_salida / "indice_facturas.json"

        # Cargar índice existente si existe
        facturas_existentes = {}
        if ruta_indice.exists():
            try:
                with open(ruta_indice, 'r', encoding='utf-8') as f:
                    indice_actual = json.load(f)
                    # Crear diccionario con archivo como key para evitar duplicados
                    for f_data in indice_actual.get('facturas', []):
                        facturas_existentes[f_data['archivo']] = f_data
            except:
                pass

        # Agregar/actualizar facturas nuevas
        for factura in facturas_nuevas:
            archivo = factura.generar_nombre_archivo() + ".pdf"
            facturas_existentes[archivo] = {
                'numero_albaran': factura.numero_albaran,
                'fecha': factura.fecha,
                'cliente': factura.cliente,
                'pagina_origen': factura.pagina_origen,
                'archivo': archivo
            }

        # Sincronizar con PDFs existentes en la carpeta output
        # Eliminar del índice las facturas cuyos PDFs ya no existen
        pdfs_en_carpeta = set(p.name for p in self.carpeta_salida.glob("*.pdf"))
        facturas_sincronizadas = {
            archivo: datos
            for archivo, datos in facturas_existentes.items()
            if archivo in pdfs_en_carpeta
        }

        # Crear índice final
        indice = {
            'fecha_procesamiento': datetime.now().isoformat(),
            'total_facturas': len(facturas_sincronizadas),
            'facturas': list(facturas_sincronizadas.values())
        }

        with open(ruta_indice, 'w', encoding='utf-8') as f:
            json.dump(indice, f, ensure_ascii=False, indent=2)

        print(f"✓ Índice actualizado: {len(facturas_sincronizadas)} facturas totales")

    def procesar_todos_los_pdfs(self) -> list[DatosFactura]:
        """
        Procesa todos los archivos PDF en la carpeta de entrada.

        Returns:
            Lista con todas las facturas procesadas de todos los PDFs
        """
        # Buscar todos los PDFs en la carpeta de entrada
        pdfs_encontrados = list(self.carpeta_entrada.glob("*.pdf"))

        if not pdfs_encontrados:
            print(f"⚠️  No se encontraron archivos PDF en {self.carpeta_entrada}")
            return []

        print(f"\n{'='*60}")
        print(f"📁 Se encontraron {len(pdfs_encontrados)} archivo(s) PDF para procesar")
        print(f"{'='*60}\n")

        todas_las_facturas = []

        for idx, pdf_path in enumerate(pdfs_encontrados, 1):
            print(f"\n{'#'*60}")
            print(f"📄 Procesando archivo {idx}/{len(pdfs_encontrados)}: {pdf_path.name}")
            print(f"{'#'*60}\n")

            facturas = self.procesar_pdf(pdf_path.name)
            todas_las_facturas.extend(facturas)

            # ============================================================
            # OPCIONAL: Eliminar PDF de input después de procesarlo
            # Descomenta las siguientes líneas para activar esta función
            # ============================================================
            # try:
            #     pdf_path.unlink()  # Elimina el archivo PDF
            #     print(f"🗑️  Archivo eliminado de input: {pdf_path.name}")
            # except Exception as e:
            #     print(f"⚠️  No se pudo eliminar {pdf_path.name}: {e}")
            # ============================================================

        print(f"\n{'='*60}")
        print(f"✅ PROCESO COMPLETADO")
        print(f"   - Archivos procesados: {len(pdfs_encontrados)}")
        print(f"   - Facturas extraídas: {len(todas_las_facturas)}")
        print(f"{'='*60}\n")

        return todas_las_facturas


# Ejecución principal
if __name__ == "__main__":
    # Crear instancia del gestor
    gestor = GestorFacturas(
        carpeta_entrada="data/input-facturas",
        carpeta_salida="data/output-facturas",
        idiomas=['es', 'en'],
        usar_gpu=False  # Cambiar a True si tienes GPU NVIDIA con CUDA
    )

    # Procesar TODOS los PDFs de la carpeta input
    facturas = gestor.procesar_todos_los_pdfs()
