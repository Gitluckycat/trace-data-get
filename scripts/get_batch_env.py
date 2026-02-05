"""
批量下载MGX平台智能体轨迹文件

功能:
- 从Grade表筛选高质量对话(Grade 4.0/5.0)
- 多线程并发下载.MGXEnv.json文件
- 支持断点续传和失败重试
- 实时进度显示和统计
"""

import json
import logging
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
from typing import List, Dict

import pandas as pd
import requests
import yaml
from tqdm import tqdm


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class EnvFileDownloader:
    """MGX环境文件批量下载器"""
    
    def __init__(self, config_path: str = "config.yaml"):
        """
        初始化下载器
        
        Args:
            config_path: 配置文件路径
        """
        self.config = self._load_config(config_path)
        self.auth = self.config['auth']
        self.version_id = self.config['filter']['version_id']
        self.target_grades = self.config['filter']['target_grades']
        
        # 路径配置
        self.grade_file = Path(self.config['paths']['grade_file'])
        self.output_dir = Path(self.config['paths']['raw_data_dir'])
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 下载配置
        self.max_workers = self.config['download']['max_workers']
        self.max_files = self.config['download']['max_files']
        self.timeout = self.config['download']['timeout']
        self.retry_times = self.config['download']['retry_times']
        
        # 线程安全的统计
        self.lock = Lock()
        self.stats = {
            "success": 0,
            "failed": 0,
            "skipped": 0,
            "completed": 0
        }
        self.failed_chat_ids = []
        
    def _load_config(self, config_path: str) -> dict:
        """加载配置文件"""
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    
    def load_chat_ids(self) -> List[str]:
        """
        从Grade表加载符合条件的chat_id列表
        
        Returns:
            chat_id列表
        """
        logger.info(f"Loading grade data from: {self.grade_file}")
        
        if not self.grade_file.exists():
            logger.error(f"Grade file not found: {self.grade_file}")
            raise FileNotFoundError(f"Grade file not found: {self.grade_file}")
        
        df = pd.read_excel(self.grade_file)
        logger.info(f"Total records in grade file: {len(df)}")
        
        # 筛选条件: version_id匹配 且 grade在目标范围内
        filtered_df = df[
            (df["version:"] == self.version_id) &
            (df["grade:"].isin(self.target_grades))
        ]
        logger.info(f"Filtered records (version={self.version_id}, grades={self.target_grades}): {len(filtered_df)}")
        
        # 去重并保留最高grade
        chat_ids = (
            filtered_df.groupby("chat_id:")["grade:"]
            .max()
            .index.tolist()[:self.max_files]
        )
        
        logger.info(f"Unique chat_ids to download: {len(chat_ids)}")
        return chat_ids
    
    def download_single_file(self, chat_id: str) -> Dict[str, any]:
        """
        下载单个环境文件
        
        Args:
            chat_id: 对话ID
            
        Returns:
            下载结果字典
        """
        output_file = self.output_dir / f"{chat_id}_env_{self.version_id}.json"
        
        # 检查文件是否已存在
        if output_file.exists():
            with self.lock:
                self.stats["skipped"] += 1
            return {"status": "skipped", "chat_id": chat_id, "message": "File already exists"}
        
        url = (
            f"https://mgx.dev/api/v1/public/chats/{chat_id}/versions/{self.version_id}/files/download?"
            f"path=%2Fchats%2F{chat_id}%2Fworkspace%2F.MGXEnv.json"
        )
        headers = {"authorization": self.auth}
        
        # 重试机制
        for attempt in range(self.retry_times):
            try:
                response = requests.get(url, headers=headers, timeout=self.timeout)
                response.raise_for_status()
                
                # 保存文件
                output_file.write_text(response.text, encoding="utf-8")
                
                with self.lock:
                    self.stats["success"] += 1
                
                return {"status": "success", "chat_id": chat_id}
                
            except requests.exceptions.Timeout:
                if attempt < self.retry_times - 1:
                    logger.warning(f"Timeout for {chat_id}, retrying ({attempt + 1}/{self.retry_times})...")
                    continue
                else:
                    error_msg = f"Timeout after {self.retry_times} attempts"
                    
            except requests.exceptions.RequestException as e:
                error_msg = str(e)
                break
                
            except Exception as e:
                error_msg = f"Unexpected error: {str(e)}"
                break
        
        # 失败处理
        with self.lock:
            self.stats["failed"] += 1
            self.failed_chat_ids.append(chat_id)
        
        return {"status": "failed", "chat_id": chat_id, "error": error_msg}
    
    def download_batch(self, chat_ids: List[str]):
        """
        批量下载环境文件
        
        Args:
            chat_ids: chat_id列表
        """
        logger.info(f"Starting parallel downloads with {self.max_workers} workers...")
        logger.info(f"Total files to download: {len(chat_ids)}")
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交所有任务
            future_to_chat_id = {
                executor.submit(self.download_single_file, chat_id): chat_id
                for chat_id in chat_ids
            }
            
            # 使用tqdm显示进度
            with tqdm(total=len(chat_ids), desc="Downloading", unit="file") as pbar:
                for future in as_completed(future_to_chat_id):
                    result = future.result()
                    
                    with self.lock:
                        self.stats["completed"] += 1
                    
                    # 更新进度条描述
                    pbar.set_postfix({
                        "success": self.stats["success"],
                        "failed": self.stats["failed"],
                        "skipped": self.stats["skipped"]
                    })
                    pbar.update(1)
    
    def print_summary(self, total_chat_ids: int):
        """打印下载统计摘要"""
        print("\n" + "=" * 60)
        print("Download Summary:")
        print(f"  Total chat_ids: {total_chat_ids}")
        print(f"  Success: {self.stats['success']}")
        print(f"  Failed: {self.stats['failed']}")
        print(f"  Skipped (already exists): {self.stats['skipped']}")
        print(f"  Completed: {self.stats['completed']}")
        
        if self.stats['success'] > 0:
            success_rate = self.stats['success'] / total_chat_ids * 100
            print(f"  Success rate: {success_rate:.2f}%")
        
        print(f"\nOutput directory: {self.output_dir.absolute()}")
        
        # 保存失败的chat_id列表
        if self.failed_chat_ids:
            failed_file = self.output_dir / "failed_chat_ids.txt"
            failed_file.write_text("\n".join(self.failed_chat_ids), encoding="utf-8")
            print(f"\nFailed chat_ids saved to: {failed_file}")
        
        print("=" * 60)
    
    def run(self):
        """执行完整的下载流程"""
        try:
            # 加载chat_id列表
            chat_ids = self.load_chat_ids()
            
            if not chat_ids:
                logger.warning("No chat_ids to download. Exiting.")
                return
            
            # 批量下载
            self.download_batch(chat_ids)
            
            # 打印统计
            self.print_summary(len(chat_ids))
            
        except Exception as e:
            logger.error(f"Error in download process: {e}", exc_info=True)
            raise


def main():
    """主函数"""
    # 获取项目根目录
    project_root = Path(__file__).parent.parent
    config_path = project_root / "config.yaml"
    
    # 创建下载器并运行
    downloader = EnvFileDownloader(str(config_path))
    downloader.run()


if __name__ == "__main__":
    main()