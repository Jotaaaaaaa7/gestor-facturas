# 📄 Gestor de Facturas

Sistema automatizado para procesar, extraer datos y gestionar facturas PDF escaneadas usando OCR.

## 🚀 Características

- **OCR inteligente**: Extrae texto de PDFs escaneados usando EasyOCR
- **Extracción automática de datos**: Número de albarán, fecha y código de cliente
- **Procesamiento masivo**: Procesa automáticamente todos los PDFs en la carpeta `input-facturas`
- **Índice incremental**: No sobrescribe datos previos, mantiene historial completo
- **Interfaz web**: Visualiza y busca facturas con Streamlit
- **Paginación optimizada**: Maneja miles de facturas sin problemas de rendimiento
- **Filtrado avanzado**: Por albarán, cliente y mes
- **Descarga individual**: Descarga PDFs individuales desde la interfaz

## 🎯 Uso

### 1. Procesar facturas

Coloca todos tus PDFs en la carpeta `input-facturas` y ejecuta:

```bash
python main.py
```

El script:
- ✅ Procesa **todos los PDFs** de la carpeta automáticamente
- ✅ Extrae cada página como factura individual
- ✅ Nombra los archivos: `numeroalbaran_codigocliente_fecha.pdf`
- ✅ Actualiza el índice JSON de forma **incremental** (no sobrescribe)
- ✅ Sincroniza el índice con las facturas existentes

### 2. Visualizar facturas

```bash
streamlit run app.py
```

## 🔄 Funcionamiento del índice incremental

El sistema mantiene un índice maestro que:

1. **No sobrescribe**: Al procesar nuevos PDFs, agrega facturas al índice existente
2. **Evita duplicados**: Usa el nombre del archivo como clave única
3. **Sincroniza automáticamente**: Elimina del índice facturas cuyos PDFs fueron borrados
4. **Mantiene historial**: Todas las facturas procesadas permanecen en el índice

