export type ExportRow = Record<string, unknown>;
export type ChartExportType = "bar" | "line";

type ChartPoint = {
  label: string;
  value: number;
};

export function downloadChartImage(container: HTMLElement | null, filename: string) {
  const svg = container?.querySelector("svg");
  if (!svg) {
    throw new Error("Chart image is not ready.");
  }

  const bounds = svg.getBoundingClientRect();
  const width = Math.max(1, Math.ceil(bounds.width || Number(svg.getAttribute("width")) || 800));
  const height = Math.max(1, Math.ceil(bounds.height || Number(svg.getAttribute("height")) || 420));
  const clone = svg.cloneNode(true) as SVGSVGElement;
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  clone.setAttribute("width", String(width));
  clone.setAttribute("height", String(height));
  clone.setAttribute("viewBox", clone.getAttribute("viewBox") || `0 0 ${width} ${height}`);

  const svgText = new XMLSerializer().serializeToString(clone);
  const image = new Image();
  const svgUrl = URL.createObjectURL(new Blob([svgText], { type: "image/svg+xml;charset=utf-8" }));

  image.onload = () => {
    const canvas = document.createElement("canvas");
    const scale = Math.min(3, Math.max(2, window.devicePixelRatio || 2));
    canvas.width = width * scale;
    canvas.height = height * scale;
    const context = canvas.getContext("2d");
    if (!context) {
      URL.revokeObjectURL(svgUrl);
      return;
    }
    context.fillStyle = "#ffffff";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.scale(scale, scale);
    context.drawImage(image, 0, 0, width, height);
    URL.revokeObjectURL(svgUrl);
    canvas.toBlob((blob) => {
      if (blob) downloadBlob(blob, `${filename}.png`);
    }, "image/png");
  };

  image.onerror = () => URL.revokeObjectURL(svgUrl);
  image.src = svgUrl;
}

export function downloadChartExcel(rows: ExportRow[], filename: string, chartType: ChartExportType) {
  const points = normalizeChartPoints(rows);
  const workbook = buildChartWorkbook(filename, points, chartType);
  const blob = new Blob([workbook], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
  downloadBlob(blob, `${filename}.xlsx`);
}

export function safeExportFilename(value: string) {
  const normalized = value.trim().replace(/[\\/:*?"<>|]+/g, "-").replace(/\s+/g, "-");
  return (normalized || "chart").slice(0, 80);
}

function normalizeChartPoints(rows: ExportRow[]): ChartPoint[] {
  const points = rows
    .map((row) => ({
      label: String(row.label ?? row.name ?? row.date ?? row.hour ?? ""),
      value: Number(row.value ?? row.count ?? 0),
    }))
    .filter((point) => point.label && Number.isFinite(point.value));
  return points.length ? points : [{ label: "No data", value: 0 }];
}

function buildChartWorkbook(title: string, points: ChartPoint[], chartType: ChartExportType) {
  const sheetName = safeSheetName(title);
  const files: Record<string, string | Uint8Array> = {
    "[Content_Types].xml": contentTypes(),
    "_rels/.rels": rootRels(),
    "docProps/core.xml": coreProps(title),
    "docProps/app.xml": appProps(),
    "xl/workbook.xml": workbookXml(sheetName),
    "xl/_rels/workbook.xml.rels": workbookRels(),
    "xl/worksheets/sheet1.xml": sheetXml(points),
    "xl/worksheets/_rels/sheet1.xml.rels": sheetRels(),
    "xl/drawings/drawing1.xml": drawingXml(),
    "xl/drawings/_rels/drawing1.xml.rels": drawingRels(),
    "xl/charts/chart1.xml": chartXml(title, sheetName, points, chartType),
  };
  return zipStore(files);
}

function contentTypes() {
  return xmlDecl(`\
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/drawings/drawing1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/>
  <Override PartName="/xl/charts/chart1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml"/>
</Types>`);
}

function rootRels() {
  return xmlDecl(`\
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>`);
}

function coreProps(title: string) {
  const now = new Date().toISOString();
  return xmlDecl(`\
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:title>${escapeXml(title)}</dc:title>
  <dc:creator>WhatsApp Insight</dc:creator>
  <cp:lastModifiedBy>WhatsApp Insight</cp:lastModifiedBy>
  <dcterms:created xsi:type="dcterms:W3CDTF">${now}</dcterms:created>
  <dcterms:modified xsi:type="dcterms:W3CDTF">${now}</dcterms:modified>
</cp:coreProperties>`);
}

function appProps() {
  return xmlDecl(`\
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
  <Application>WhatsApp Insight</Application>
</Properties>`);
}

function workbookXml(sheetName: string) {
  return xmlDecl(`\
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>
    <sheet name="${escapeXml(sheetName)}" sheetId="1" r:id="rId1"/>
  </sheets>
</workbook>`);
}

function workbookRels() {
  return xmlDecl(`\
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
</Relationships>`);
}

function sheetXml(points: ChartPoint[]) {
  const rows = [
    `<row r="1"><c r="A1" t="inlineStr"><is><t>label</t></is></c><c r="B1" t="inlineStr"><is><t>value</t></is></c></row>`,
    ...points.map((point, index) => {
      const row = index + 2;
      return `<row r="${row}"><c r="A${row}" t="inlineStr"><is><t>${escapeXml(point.label)}</t></is></c><c r="B${row}"><v>${point.value}</v></c></row>`;
    }),
  ].join("");

  return xmlDecl(`\
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <cols>
    <col min="1" max="1" width="22" customWidth="1"/>
    <col min="2" max="2" width="12" customWidth="1"/>
  </cols>
  <sheetData>${rows}</sheetData>
  <drawing r:id="rId1"/>
</worksheet>`);
}

function sheetRels() {
  return xmlDecl(`\
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing" Target="../drawings/drawing1.xml"/>
</Relationships>`);
}

function drawingXml() {
  return xmlDecl(`\
<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
  <xdr:twoCellAnchor>
    <xdr:from><xdr:col>3</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>1</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from>
    <xdr:to><xdr:col>13</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>22</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:to>
    <xdr:graphicFrame macro="">
      <xdr:nvGraphicFramePr>
        <xdr:cNvPr id="2" name="Chart 1"/>
        <xdr:cNvGraphicFramePr/>
      </xdr:nvGraphicFramePr>
      <xdr:xfrm>
        <a:off x="0" y="0"/>
        <a:ext cx="0" cy="0"/>
      </xdr:xfrm>
      <a:graphic>
        <a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart">
          <c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="rId1"/>
        </a:graphicData>
      </a:graphic>
    </xdr:graphicFrame>
    <xdr:clientData/>
  </xdr:twoCellAnchor>
</xdr:wsDr>`);
}

function drawingRels() {
  return xmlDecl(`\
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/chart" Target="../charts/chart1.xml"/>
</Relationships>`);
}

function chartXml(title: string, sheetName: string, points: ChartPoint[], chartType: ChartExportType) {
  const lastRow = points.length + 1;
  const sheetRef = quoteSheetName(sheetName);
  const chartBody = chartType === "line" ? lineChartXml(sheetRef, lastRow, points) : barChartXml(sheetRef, lastRow, points);

  return xmlDecl(`\
<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <c:chart>
    <c:title>
      <c:tx><c:rich><a:bodyPr/><a:lstStyle/><a:p><a:r><a:t>${escapeXml(title)}</a:t></a:r></a:p></c:rich></c:tx>
      <c:layout/>
    </c:title>
    <c:plotArea>
      <c:layout/>
      ${chartBody}
      <c:catAx>
        <c:axId val="10"/>
        <c:scaling><c:orientation val="minMax"/></c:scaling>
        <c:delete val="0"/>
        <c:axPos val="b"/>
        <c:tickLblPos val="nextTo"/>
        <c:crossAx val="20"/>
        <c:crosses val="autoZero"/>
        <c:auto val="1"/>
        <c:lblAlgn val="ctr"/>
        <c:lblOffset val="100"/>
      </c:catAx>
      <c:valAx>
        <c:axId val="20"/>
        <c:scaling><c:orientation val="minMax"/></c:scaling>
        <c:delete val="0"/>
        <c:axPos val="l"/>
        <c:majorGridlines/>
        <c:numFmt formatCode="General" sourceLinked="1"/>
        <c:tickLblPos val="nextTo"/>
        <c:crossAx val="10"/>
        <c:crosses val="autoZero"/>
        <c:crossBetween val="between"/>
      </c:valAx>
    </c:plotArea>
    <c:legend><c:legendPos val="r"/><c:layout/></c:legend>
    <c:plotVisOnly val="1"/>
  </c:chart>
</c:chartSpace>`);
}

function lineChartXml(sheetRef: string, lastRow: number, points: ChartPoint[]) {
  return `\
<c:lineChart>
  <c:grouping val="standard"/>
  <c:ser>
    <c:idx val="0"/>
    <c:order val="0"/>
    <c:tx><c:strRef><c:f>${sheetRef}!$B$1</c:f></c:strRef></c:tx>
    <c:cat>${categoryReference(sheetRef, lastRow, points)}</c:cat>
    <c:val>${valueReference(sheetRef, lastRow, points)}</c:val>
    <c:smooth val="0"/>
  </c:ser>
  <c:marker val="1"/>
  <c:axId val="10"/>
  <c:axId val="20"/>
</c:lineChart>`;
}

function barChartXml(sheetRef: string, lastRow: number, points: ChartPoint[]) {
  return `\
<c:barChart>
  <c:barDir val="col"/>
  <c:grouping val="clustered"/>
  <c:varyColors val="1"/>
  <c:ser>
    <c:idx val="0"/>
    <c:order val="0"/>
    <c:tx><c:strRef><c:f>${sheetRef}!$B$1</c:f></c:strRef></c:tx>
    <c:cat>${categoryReference(sheetRef, lastRow, points)}</c:cat>
    <c:val>${valueReference(sheetRef, lastRow, points)}</c:val>
  </c:ser>
  <c:axId val="10"/>
  <c:axId val="20"/>
</c:barChart>`;
}

function categoryReference(sheetRef: string, lastRow: number, points: ChartPoint[]) {
  return `\
<c:strRef>
  <c:f>${sheetRef}!$A$2:$A$${lastRow}</c:f>
  <c:strCache>
    <c:ptCount val="${points.length}"/>
    ${points.map((point, index) => `<c:pt idx="${index}"><c:v>${escapeXml(point.label)}</c:v></c:pt>`).join("")}
  </c:strCache>
</c:strRef>`;
}

function valueReference(sheetRef: string, lastRow: number, points: ChartPoint[]) {
  return `\
<c:numRef>
  <c:f>${sheetRef}!$B$2:$B$${lastRow}</c:f>
  <c:numCache>
    <c:formatCode>General</c:formatCode>
    <c:ptCount val="${points.length}"/>
    ${points.map((point, index) => `<c:pt idx="${index}"><c:v>${point.value}</c:v></c:pt>`).join("")}
  </c:numCache>
</c:numRef>`;
}

function safeSheetName(value: string) {
  const name = value.replace(/[\[\]:*?/\\]/g, " ").trim() || "Chart";
  return name.slice(0, 31);
}

function quoteSheetName(value: string) {
  return `'${value.replace(/'/g, "''")}'`;
}

function xmlDecl(value: string) {
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n${value}`;
}

function escapeXml(value: string) {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function zipStore(files: Record<string, string | Uint8Array>) {
  const encoder = new TextEncoder();
  const localParts: Uint8Array[] = [];
  const centralParts: Uint8Array[] = [];
  let offset = 0;

  Object.entries(files).forEach(([name, content]) => {
    const nameBytes = encoder.encode(name);
    const data = typeof content === "string" ? encoder.encode(content) : content;
    const crc = crc32(data);
    const local = zipLocalHeader(nameBytes, data, crc);
    localParts.push(local, data);
    centralParts.push(zipCentralDirectoryHeader(nameBytes, data, crc, offset));
    offset += local.length + data.length;
  });

  const centralSize = centralParts.reduce((sum, part) => sum + part.length, 0);
  const end = zipEndRecord(Object.keys(files).length, centralSize, offset);
  return concatBytes([...localParts, ...centralParts, end]);
}

function zipLocalHeader(name: Uint8Array, data: Uint8Array, crc: number) {
  const header = new Uint8Array(30 + name.length);
  const view = new DataView(header.buffer);
  view.setUint32(0, 0x04034b50, true);
  view.setUint16(4, 20, true);
  view.setUint16(6, 2048, true);
  view.setUint16(8, 0, true);
  view.setUint16(10, 0, true);
  view.setUint16(12, 0, true);
  view.setUint32(14, crc, true);
  view.setUint32(18, data.length, true);
  view.setUint32(22, data.length, true);
  view.setUint16(26, name.length, true);
  header.set(name, 30);
  return header;
}

function zipCentralDirectoryHeader(name: Uint8Array, data: Uint8Array, crc: number, offset: number) {
  const header = new Uint8Array(46 + name.length);
  const view = new DataView(header.buffer);
  view.setUint32(0, 0x02014b50, true);
  view.setUint16(4, 20, true);
  view.setUint16(6, 20, true);
  view.setUint16(8, 2048, true);
  view.setUint16(10, 0, true);
  view.setUint16(12, 0, true);
  view.setUint16(14, 0, true);
  view.setUint32(16, crc, true);
  view.setUint32(20, data.length, true);
  view.setUint32(24, data.length, true);
  view.setUint16(28, name.length, true);
  view.setUint32(42, offset, true);
  header.set(name, 46);
  return header;
}

function zipEndRecord(fileCount: number, centralSize: number, centralOffset: number) {
  const end = new Uint8Array(22);
  const view = new DataView(end.buffer);
  view.setUint32(0, 0x06054b50, true);
  view.setUint16(8, fileCount, true);
  view.setUint16(10, fileCount, true);
  view.setUint32(12, centralSize, true);
  view.setUint32(16, centralOffset, true);
  return end;
}

function concatBytes(parts: Uint8Array[]) {
  const total = parts.reduce((sum, part) => sum + part.length, 0);
  const output = new Uint8Array(total);
  let offset = 0;
  parts.forEach((part) => {
    output.set(part, offset);
    offset += part.length;
  });
  return output;
}

const CRC_TABLE = Array.from({ length: 256 }, (_, index) => {
  let value = index;
  for (let bit = 0; bit < 8; bit += 1) {
    value = value & 1 ? 0xedb88320 ^ (value >>> 1) : value >>> 1;
  }
  return value >>> 0;
});

function crc32(data: Uint8Array) {
  let crc = 0xffffffff;
  for (const byte of data) {
    crc = CRC_TABLE[(crc ^ byte) & 0xff] ^ (crc >>> 8);
  }
  return (crc ^ 0xffffffff) >>> 0;
}

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 10000);
}
