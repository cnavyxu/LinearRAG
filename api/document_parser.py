"""
文档解析模块 - 支持PDF、图片、Word等格式的解析和分块
"""
import os
import io
import logging
from typing import List, Optional
import hashlib

logger = logging.getLogger(__name__)


class DocumentParser:
    """文档解析器 - 支持多种格式的文档解析"""
    
    # 默认分块大小
    DEFAULT_CHUNK_SIZE = 500
    # 默认重叠字符数
    DEFAULT_OVERLAP = 50
    
    def __init__(self, chunk_size: int = DEFAULT_CHUNK_SIZE, overlap: int = DEFAULT_OVERLAP):
        self.chunk_size = chunk_size
        self.overlap = overlap
    
    def parse_file(self, file_content: bytes, file_extension: str, file_name: str = "") -> List[str]:
        """
        解析文件并返回文本块列表
        
        Args:
            file_content: 文件内容字节
            file_extension: 文件扩展名（如.pdf, .png, .jpg等）
            file_name: 文件名（可选）
            
        Returns:
            文本块列表
        """
        ext = file_extension.lower().lstrip('.')
        
        if ext == 'pdf':
            return self.parse_pdf(file_content)
        elif ext in ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp']:
            return self.parse_image(file_content, file_name)
        elif ext == 'txt':
            return self.parse_text(file_content)
        elif ext == 'docx':
            return self.parse_docx(file_content)
        elif ext == 'json':
            return self.parse_json(file_content)
        else:
            raise ValueError(f"不支持的文件格式: {ext}")
    
    def parse_pdf(self, file_content: bytes) -> List[str]:
        """解析PDF文件，提取文本并分块"""
        import pdfplumber
        
        try:
            all_text = []
            with pdfplumber.open(io.BytesIO(file_content)) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    text = page.extract_text()
                    if text:
                        all_text.append(f"[页面 {page_num}]\n{text}")
            
            full_text = "\n\n".join(all_text)
            
            if not full_text.strip():
                logger.warning("PDF中未提取到文本，可能为扫描版PDF")
                return []
            
            return self.chunk_text(full_text)
            
        except Exception as e:
            logger.error(f"解析PDF失败: {e}")
            raise ValueError(f"解析PDF文件失败: {str(e)}")
    
    def parse_image(self, file_content: bytes, file_name: str = "") -> List[str]:
        """解析图片文件，使用OCR提取文本"""
        import pytesseract
        from PIL import Image
        
        try:
            image = Image.open(io.BytesIO(file_content))
            
            # 如果是RGBA模式，转换为RGB
            if image.mode == 'RGBA':
                # 创建一个白色背景
                background = Image.new('RGB', image.size, (255, 255, 255))
                background.paste(image, mask=image.split()[3])
                image = background
            elif image.mode != 'RGB':
                image = image.convert('RGB')
            
            # 使用OCR提取文本
            text = pytesseract.image_to_string(image, lang='chi_sim+eng')
            
            if not text.strip():
                logger.warning("图片中未识别到文本")
                return []
            
            # 添加文件来源信息
            source_info = f"[图片文件: {file_name}]" if file_name else "[图片]"
            full_text = f"{source_info}\n{text}"
            
            return self.chunk_text(full_text)
            
        except Exception as e:
            logger.error(f"解析图片失败: {e}")
            raise ValueError(f"解析图片文件失败: {str(e)}")
    
    def parse_text(self, file_content: bytes) -> List[str]:
        """解析纯文本文件"""
        try:
            # 尝试多种编码
            for encoding in ['utf-8', 'gbk', 'gb2312', 'latin-1']:
                try:
                    text = file_content.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                text = file_content.decode('utf-8', errors='ignore')
            
            return self.chunk_text(text)
            
        except Exception as e:
            logger.error(f"解析文本文件失败: {e}")
            raise ValueError(f"解析文本文件失败: {str(e)}")
    
    def parse_docx(self, file_content: bytes) -> List[str]:
        """解析Word文档"""
        try:
            from docx import Document
            
            doc = Document(io.BytesIO(file_content))
            paragraphs = []
            
            for para in doc.paragraphs:
                if para.text.strip():
                    paragraphs.append(para.text)
            
            # 也提取表格内容
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join(cell.text for cell in row.cells)
                    if row_text.strip():
                        paragraphs.append(row_text)
            
            full_text = "\n\n".join(paragraphs)
            
            if not full_text.strip():
                logger.warning("Word文档中未提取到内容")
                return []
            
            return self.chunk_text(full_text)
            
        except Exception as e:
            logger.error(f"解析Word文档失败: {e}")
            raise ValueError(f"解析Word文档失败: {str(e)}")
    
    def parse_json(self, file_content: bytes) -> List[str]:
        """解析JSON文件"""
        import json
        
        try:
            data = json.loads(file_content.decode('utf-8'))
            
            passages = []
            
            # 支持多种格式
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, str):
                        passages.append(item)
                    elif isinstance(item, dict):
                        if 'text' in item:
                            passages.append(item['text'])
                        elif 'content' in item:
                            passages.append(item['content'])
                        elif 'chunk' in item:
                            passages.append(item['chunk'])
            
            elif isinstance(data, dict):
                if 'chunks' in data:
                    for chunk in data['chunks']:
                        if isinstance(chunk, str):
                            passages.append(chunk)
                        elif isinstance(chunk, dict) and 'text' in chunk:
                            passages.append(chunk['text'])
                elif 'documents' in data:
                    for doc in data['documents']:
                        if isinstance(doc, str):
                            passages.append(doc)
                        elif isinstance(doc, dict) and 'content' in doc:
                            passages.append(doc['content'])
                elif 'passages' in data:
                    for passage in data['passages']:
                        if isinstance(passage, str):
                            passages.append(passage)
                        elif isinstance(passage, dict) and 'text' in passage:
                            passages.append(passage['text'])
            
            return passages
            
        except Exception as e:
            logger.error(f"解析JSON文件失败: {e}")
            raise ValueError(f"解析JSON文件失败: {str(e)}")
    
    def chunk_text(self, text: str) -> List[str]:
        """
        将文本分割成块
        
        Args:
            text: 输入文本
            
        Returns:
            文本块列表
        """
        if not text or not text.strip():
            return []
        
        # 清理文本
        text = self._clean_text(text)
        
        if len(text) <= self.chunk_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + self.chunk_size
            
            if end >= len(text):
                chunks.append(text[start:])
                break
            
            # 尝试在句子边界处分割
            chunk = text[start:end]
            
            # 查找最后一个句子结束符
            for sep in ['。', '！', '？', '.', '!', '?', '\n', '；', ';']:
                last_sep = chunk.rfind(sep)
                if last_sep > len(chunk) // 2:
                    end = start + last_sep + 1
                    break
            
            chunks.append(text[start:end].strip())
            start = end - self.overlap
        
        # 过滤空块
        return [c for c in chunks if c.strip()]
    
    def _clean_text(self, text: str) -> str:
        """清理文本"""
        # 替换多个空白字符为单个空格
        import re
        text = re.sub(r'\s+', ' ', text)
        # 替换多个换行为双换行
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()


def get_file_extension(filename: str) -> str:
    """获取文件扩展名"""
    if '.' in filename:
        return filename.rsplit('.', 1)[1]
    return ''


def generate_file_id(content: bytes) -> str:
    """生成文件ID"""
    return hashlib.md5(content).hexdigest()[:12]
