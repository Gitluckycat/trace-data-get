"""
HBase Grade表数据获取脚本

功能:
- 从HBase获取Grade评分数据
- 生成Excel格式的Grade表
- 本脚本提供模拟数据生成功能用于测试
"""

import logging
from pathlib import Path
from datetime import datetime
import random

import pandas as pd
import yaml


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class GradeTableGenerator:
    """Grade表生成器"""
    
    def __init__(self, config_path: str = "config.yaml"):
        """
        初始化生成器
        
        Args:
            config_path: 配置文件路径
        """
        self.config = self._load_config(config_path)
        self.grade_file = Path(self.config['paths']['grade_file'])
        self.grade_file.parent.mkdir(parents=True, exist_ok=True)
        
    def _load_config(self, config_path: str) -> dict:
        """加载配置文件"""
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    
    def generate_sample_data(self, num_samples: int = 1000) -> pd.DataFrame:
        """
        生成示例Grade数据
        
        Args:
            num_samples: 生成样本数量
            
        Returns:
            DataFrame格式的Grade表
        """
        logger.info(f"Generating {num_samples} sample grade records...")
        
        data = {
            "date": [],
            "rowkey": [],
            "chat_id:": [],
            "grade:": [],
            "timestamp": [],
            "version:": []
        }
        
        # 生成日期
        date_str = datetime.now().strftime("%Y%m%d")
        
        for i in range(num_samples):
            # 生成随机chat_id (32位十六进制)
            chat_id = ''.join(random.choices('0123456789abcdef', k=32))
            
            # 生成rowkey
            rowkey = f"{date_str}_{chat_id}"
            
            # 随机生成grade (0.0-5.0, 重点在4.0和5.0)
            grade_pool = [0.0, 1.0, 2.0, 3.0, 4.0, 4.0, 4.0, 5.0, 5.0, 5.0]
            grade = random.choice(grade_pool)
            
            # 生成时间戳
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            
            # 版本 (主要是v1, 少量v2)
            version = random.choices(["v1", "v2"], weights=[0.9, 0.1])[0]
            
            data["date"].append(date_str)
            data["rowkey"].append(rowkey)
            data["chat_id:"].append(chat_id)
            data["grade:"].append(grade)
            data["timestamp"].append(timestamp)
            data["version:"].append(version)
        
        df = pd.DataFrame(data)
        
        # 统计信息
        grade_counts = df["grade:"].value_counts().sort_index()
        logger.info(f"Grade distribution:\n{grade_counts}")
        
        version_counts = df["version:"].value_counts()
        logger.info(f"Version distribution:\n{version_counts}")
        
        return df
    
    def save_to_excel(self, df: pd.DataFrame):
        """
        保存DataFrame到Excel文件
        
        Args:
            df: Grade数据DataFrame
        """
        logger.info(f"Saving grade data to: {self.grade_file}")
        df.to_excel(self.grade_file, index=False)
        logger.info(f"Grade table saved successfully: {self.grade_file.absolute()}")
    
    def fetch_from_hbase(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        从HBase获取Grade数据 (实际实现需要HBase连接)
        
        Args:
            start_date: 开始日期 (格式: YYYYMMDD)
            end_date: 结束日期 (格式: YYYYMMDD)
            
        Returns:
            DataFrame格式的Grade表
            
        Note:
            这是一个占位函数，实际使用时需要实现HBase连接逻辑
        """
        logger.warning("HBase connection not implemented. Using sample data instead.")
        return self.generate_sample_data()
    
    def run(self, use_sample: bool = True, num_samples: int = 1000):
        """
        执行Grade表获取流程
        
        Args:
            use_sample: 是否使用示例数据
            num_samples: 示例数据数量
        """
        try:
            if use_sample:
                logger.info("Using sample data generation mode")
                df = self.generate_sample_data(num_samples)
            else:
                logger.info("Fetching data from HBase")
                # 实际环境中从HBase获取
                df = self.fetch_from_hbase("20251101", "20251130")
            
            # 保存到Excel
            self.save_to_excel(df)
            
            print("\n" + "=" * 60)
            print("Grade Table Generation Summary:")
            print(f"  Total records: {len(df)}")
            print(f"  Output file: {self.grade_file.absolute()}")
            print(f"  File size: {self.grade_file.stat().st_size / 1024:.2f} KB")
            print("=" * 60)
            
        except Exception as e:
            logger.error(f"Error generating grade table: {e}", exc_info=True)
            raise


def main():
    """主函数"""
    # 获取项目根目录
    project_root = Path(__file__).parent.parent
    config_path = project_root / "config.yaml"
    
    # 创建生成器并运行
    generator = GradeTableGenerator(str(config_path))
    
    # 使用示例数据模式，生成1000条记录
    generator.run(use_sample=True, num_samples=1000)


if __name__ == "__main__":
    main()