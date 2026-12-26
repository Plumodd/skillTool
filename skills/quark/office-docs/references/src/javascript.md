## JavaScript 生态系统

### pdf-lib - 文档操作库

pdf-lib 提供完整的 PDF 创建和修改功能，支持在 Node.js 和浏览器环境中使用。

#### 合并多份报告（使用 async/await）

```javascript
import { PDFDocument } from "pdf-lib";
import fs from "fs/promises";

async function mergeQuarterlyReports(reportPaths, outputPath) {
  /**
   * 合并季度报告
   * @param {string[]} reportPaths - 报告文件路径数组
   * @param {string} outputPath - 输出文件路径
   */

  const mergedDocument = await PDFDocument.create();

  for (const reportPath of reportPaths) {
    const reportBytes = await fs.readFile(reportPath);
    const sourceDoc = await PDFDocument.load(reportBytes);

    const copiedPages = await mergedDocument.copyPages(sourceDoc, sourceDoc.getPageIndices());

    copiedPages.forEach((page) => mergedDocument.addPage(page));
  }

  const mergedBytes = await mergedDocument.save();
  await fs.writeFile(outputPath, mergedBytes);

  console.log(`合并完成: ${outputPath}`);
}

// 使用示例
const quarterlyReports = [
  "reports/Q1_summary.pdf",
  "reports/Q2_summary.pdf",
  "reports/Q3_summary.pdf",
  "reports/Q4_summary.pdf",
];

await mergeQuarterlyReports(quarterlyReports, "reports/annual_summary.pdf");
```

#### 创建带水印的合同文档

```javascript
import { PDFDocument, rgb, StandardFonts } from "pdf-lib";
import fs from "fs/promises";

async function createContractWithWatermark(templatePath, outputPath) {
  /**
   * 创建带水印的合同
   */

  const templateBytes = await fs.readFile(templatePath);
  const contractDoc = await PDFDocument.load(templateBytes);

  const font = await contractDoc.embedFont(StandardFonts.HelveticaBold);

  // 为每一页添加水印
  const pages = contractDoc.getPages();

  for (const page of pages) {
    const { width, height } = page.getSize();

    page.drawText("DRAFT - 机密文档", {
      x: width / 2 - 100,
      y: height / 2,
      size: 48,
      font: font,
      color: rgb(0.9, 0.9, 0.9),
      opacity: 0.3,
      rotate: {
        type: "degrees",
        angle: 45,
      },
    });
  }

  const contractBytes = await contractDoc.save();
  await fs.writeFile(outputPath, contractBytes);

  console.log("合同水印添加完成");
}

// 使用示例
await createContractWithWatermark("templates/contract_template.pdf", "output/draft_contract.pdf");
```

### pdfjs-dist - 渲染引擎

PDF.js 是 Mozilla 开发的 JavaScript PDF 渲染引擎，提供浏览器和 Node.js 环境的渲染能力。

#### 批量页面文本提取（Promise.all 并行）

```javascript
import * as pdfjsLib from "pdfjs-dist";

async function extractAllTextBatch(pdfPath) {
  /**
   * 并行提取所有页面文本
   */

  const loadingTask = pdfjsLib.getDocument(pdfPath);
  const pdfDocument = await loadingTask.promise;

  const totalPages = pdfDocument.numPages;

  // 并行提取所有页面
  const pagePromises = Array.from({ length: totalPages }, (_, index) =>
    extractPageText(pdfDocument, index + 1),
  );

  const allPageTexts = await Promise.all(pagePromises);

  const fullText = allPageTexts.join("\n\n--- 页面分隔 ---\n\n");

  return {
    totalPages,
    fullText,
    pageTexts: allPageTexts,
  };
}

async function extractPageText(pdfDocument, pageNumber) {
  /**
   * 提取单页文本
   */

  const page = await pdfDocument.getPage(pageNumber);
  const textContent = await page.getTextContent();

  const textItems = textContent.items.map((item) => item.str);
  const pageText = textItems.join(" ");

  return {
    pageNumber,
    text: pageText,
    itemCount: textItems.length,
  };
}

// 使用示例
const extractionResult = await extractAllTextBatch("documents/research_paper.pdf");
console.log(`提取完成，共 ${extractionResult.totalPages} 页`);
```

#### 带布局信息的结构化提取

```javascript
import * as pdfjsLib from "pdfjs-dist";

async function extractStructuredData(pdfPath) {
  /**
   * 提取带位置信息的结构化数据
   */

  const loadingTask = pdfjsLib.getDocument(pdfPath);
  const pdfDocument = await loadingTask.promise;

  const structuredData = {
    metadata: {
      pageCount: pdfDocument.numPages,
      filename: pdfPath,
    },
    pages: [],
  };

  for (let pageNum = 1; pageNum <= pdfDocument.numPages; pageNum++) {
    const page = await pdfDocument.getPage(pageNum);
    const textContent = await page.getTextContent();

    const pageData = {
      pageNumber: pageNum,
      textBlocks: textContent.items.map((item) => ({
        content: item.str,
        position: {
          x: item.transform[4],
          y: item.transform[5],
          width: item.width,
          height: item.height,
        },
        font: item.fontName,
      })),
    };

    structuredData.pages.push(pageData);
  }

  return structuredData;
}

// 使用示例
const data = await extractStructuredData("forms/application_form.pdf");
```
