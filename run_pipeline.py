"""
完整数据管线执行脚本

功能:
- 一键执行完整的数据获取、处理和分析流程
- 支持单步执行或全流程执行
"""

import argparse
import logging
from pathlib import Path
import sys

# 添加scripts目录到路径
sys.path.insert(0, str(Path(__file__).parent / "scripts"))

from scripts.hbase import GradeTableGenerator
from scripts.get_batch_env import EnvFileDownloader
from scripts.post_process import DialogueProcessor
from scripts.eda_analysis import EDAAnalyzer


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def run_full_pipeline(config_path: str):
    """
    执行完整的数据管线
    
    Args:
        config_path: 配置文件路径
    """
    print("\n" + "=" * 70)
    print("开始执行完整数据管线".center(70))
    print("=" * 70 + "\n")
    
    try:
        # Step 1: 生成Grade表
        print("\n[Step 1/4] 生成Grade表...")
        print("-" * 70)
        generator = GradeTableGenerator(config_path)
        generator.run(use_sample=True, num_samples=1000)
        
        # Step 2: 批量下载轨迹文件
        print("\n[Step 2/4] 批量下载轨迹文件...")
        print("-" * 70)
        downloader = EnvFileDownloader(config_path)
        downloader.run()
        
        # Step 3: 数据处理与清洗
        print("\n[Step 3/4] 数据处理与清洗...")
        print("-" * 70)
        processor = DialogueProcessor(config_path)
        processor.run()
        
        # Step 4: EDA分析
        print("\n[Step 4/4] 探索性数据分析...")
        print("-" * 70)
        analyzer = EDAAnalyzer(config_path)
        analyzer.run()
        
        print("\n" + "=" * 70)
        print("数据管线执行完成!".center(70))
        print("=" * 70 + "\n")
        
    except Exception as e:
        logger.error(f"Pipeline execution failed: {e}", exc_info=True)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="带分轨迹数据管线执行脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 执行完整管线
  python run_pipeline.py --full
  
  # 仅生成Grade表
  python run_pipeline.py --step grade
  
  # 仅下载轨迹文件
  python run_pipeline.py --step download
  
  # 仅数据处理
  python run_pipeline.py --step process
  
  # 仅EDA分析
  python run_pipeline.py --step eda
        """
    )
    
    parser.add_argument(
        '--full',
        action='store_true',
        help='执行完整的数据管线'
    )
    
    parser.add_argument(
        '--step',
        choices=['grade', 'download', 'process', 'eda'],
        help='执行单个步骤'
    )
    
    parser.add_argument(
        '--config',
        default='config.yaml',
        help='配置文件路径 (默认: config.yaml)'
    )
    
    args = parser.parse_args()
    
    # 获取配置文件路径
    project_root = Path(__file__).parent
    config_path = project_root / args.config
    
    if not config_path.exists():
        logger.error(f"配置文件不存在: {config_path}")
        sys.exit(1)
    
    # 执行对应的步骤
    if args.full:
        run_full_pipeline(str(config_path))
    elif args.step:
        if args.step == 'grade':
            generator = GradeTableGenerator(str(config_path))
            generator.run(use_sample=True, num_samples=1000)
        elif args.step == 'download':
            downloader = EnvFileDownloader(str(config_path))
            downloader.run()
        elif args.step == 'process':
            processor = DialogueProcessor(str(config_path))
            processor.run()
        elif args.step == 'eda':
            analyzer = EDAAnalyzer(str(config_path))
            analyzer.run()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()