"""
数据后处理与清洗脚本

功能:
- 从.MGXEnv.json提取指定Agent的对话历史
- 清洗环境反馈信息
- 关联Grade评分
- 输出标准化JSON格式
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import yaml
from tqdm import tqdm


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DialogueProcessor:
    """对话数据处理器"""
    
    def __init__(self, config_path: str = "config.yaml"):
        """
        初始化处理器
        
        Args:
            config_path: 配置文件路径
        """
        self.config = self._load_config(config_path)
        
        # 路径配置
        self.grade_file = Path(self.config['paths']['grade_file'])
        self.input_dir = Path(self.config['paths']['raw_data_dir'])
        self.output_dir = Path(self.config['paths']['env_data_dir'])
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 筛选配置
        self.target_role = self.config['filter']['target_role']
        self.version_id = self.config['filter']['version_id']
        
        # 统计信息
        self.stats = {
            "success": 0,
            "error": 0,
            "role_not_found": 0,
            "total_messages": 0,
            "with_grade": 0,
            "without_grade": 0
        }
        
        # 加载grade映射
        self.grade_map = self._load_grade_map()
        
    def _load_config(self, config_path: str) -> dict:
        """加载配置文件"""
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    
    def _load_grade_map(self) -> Dict[str, float]:
        """
        加载grade映射表
        
        Returns:
            chat_id -> grade的映射字典
        """
        logger.info(f"Loading grade data from: {self.grade_file}")
        
        if not self.grade_file.exists():
            logger.warning(f"Grade file not found: {self.grade_file}")
            return {}
        
        df = pd.read_excel(self.grade_file)
        filtered_df = df[df["version:"] == self.version_id]
        
        # 构建映射，保留最高grade
        grade_map = {}
        for _, row in filtered_df.iterrows():
            chat_id = row["chat_id:"]
            grade = row["grade:"]
            
            if pd.notna(grade):
                if chat_id not in grade_map or grade > grade_map[chat_id]:
                    grade_map[chat_id] = float(grade)
        
        logger.info(f"Loaded {len(grade_map)} chat_ids with grades")
        return grade_map
    
    def clean_assistant_message(self, content: str) -> str:
        """
        清洗assistant消息中的环境反馈
        
        Args:
            content: 原始消息内容
            
        Returns:
            清洗后的内容
        """
        # 移除常见的环境反馈模式
        patterns_to_remove = [
            "RoleZero.reply_to_human executed: SUCCESS, human has received your reply",
            "Command RoleZero.reply_to_human executed:",
            "Command end executed:",
            "[Message] from Alex(Engineer) to Mike:",
            "Outputs: Command",
            "Refrain from resending duplicate messages."
        ]
        
        cleaned_content = content
        for pattern in patterns_to_remove:
            if pattern in cleaned_content:
                # 找到模式位置，截断之前的内容
                idx = cleaned_content.find(pattern)
                cleaned_content = cleaned_content[:idx].strip()
        
        return cleaned_content
    
    def process_dialogue(self, dialogue: List[Dict]) -> List[Dict]:
        """
        处理对话序列
        
        处理逻辑:
        1. 清洗assistant消息中的环境反馈
        2. 删除末尾的assistant消息(如果包含环境反馈)
        3. 删除末尾的user消息(保持对话完整性)
        
        Args:
            dialogue: 原始对话列表
            
        Returns:
            处理后的对话列表
        """
        if not dialogue:
            return dialogue
        
        # 清洗所有assistant消息
        for msg in dialogue:
            if msg.get("role") == "assistant" and msg.get("content"):
                msg["content"] = self.clean_assistant_message(msg["content"])
        
        # 删除末尾的assistant消息(如果为空或很短)
        while dialogue and dialogue[-1].get("role") == "assistant":
            last_content = dialogue[-1].get("content", "").strip()
            if not last_content or len(last_content) < 50:
                dialogue.pop()
            else:
                break
        
        # 删除末尾的user消息(保持对话完整性)
        if dialogue and dialogue[-1].get("role") == "user":
            dialogue.pop()
        
        return dialogue
    
    def extract_dialogue(self, env_data: dict) -> Optional[List[Dict]]:
        """
        从环境数据中提取对话历史
        
        Args:
            env_data: .MGXEnv.json数据
            
        Returns:
            对话列表或None
        """
        try:
            # 验证目标角色存在
            if self.target_role not in env_data.get("roles", {}):
                return None
            
            # 提取storage
            storage = (
                env_data["roles"][self.target_role]
                ["rc"]["memory"]["storage"]
            )
            
            # 构建对话列表
            dialogue = []
            for obj in storage:
                dialogue.append({
                    "role": obj.get("role"),
                    "content": obj.get("content"),
                    "cause_by": obj.get("cause_by")
                })
            
            return dialogue
            
        except (KeyError, TypeError) as e:
            logger.error(f"Error extracting dialogue: {e}")
            return None
    
    def process_single_file(self, input_file: Path) -> bool:
        """
        处理单个环境文件
        
        Args:
            input_file: 输入文件路径
            
        Returns:
            是否处理成功
        """
        try:
            # 读取原始数据
            data = json.loads(input_file.read_text(encoding="utf-8"))
            
            # 提取对话
            dialogue = self.extract_dialogue(data)
            
            if dialogue is None:
                self.stats["role_not_found"] += 1
                return False
            
            # 处理对话
            dialogue = self.process_dialogue(dialogue)
            
            # 构建结果
            chat_id = input_file.stem.replace(f"_env_{self.version_id}", "")
            grade = self.grade_map.get(chat_id)
            
            result = {
                "chat_id": chat_id,
                "grade": grade,
                "num_messages": len(dialogue),
                "dialogue": dialogue
            }
            
            # 写入输出文件
            output_file = self.output_dir / f"{chat_id}_dialogue.json"
            output_file.write_text(
                json.dumps(result, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            
            # 更新统计
            self.stats["success"] += 1
            self.stats["total_messages"] += len(dialogue)
            
            if grade is not None:
                self.stats["with_grade"] += 1
            else:
                self.stats["without_grade"] += 1
            
            return True
            
        except Exception as e:
            logger.error(f"Error processing {input_file.name}: {e}")
            self.stats["error"] += 1
            return False
    
    def process_batch(self):
        """批量处理所有环境文件"""
        env_files = list(self.input_dir.glob(f"*_env_{self.version_id}.json"))
        
        if not env_files:
            logger.warning(f"No environment files found in {self.input_dir}")
            return
        
        logger.info(f"Found {len(env_files)} environment files to process")
        
        # 使用tqdm显示进度
        for env_file in tqdm(env_files, desc="Processing", unit="file"):
            self.process_single_file(env_file)
    
    def print_summary(self):
        """打印处理统计摘要"""
        print("\n" + "=" * 60)
        print("Processing Summary:")
        print(f"  Success: {self.stats['success']}")
        print(f"  Failed: {self.stats['error']}")
        print(f"  Role not found: {self.stats['role_not_found']}")
        print(f"  Total messages: {self.stats['total_messages']}")
        
        if self.stats['success'] > 0:
            avg_messages = self.stats['total_messages'] / self.stats['success']
            print(f"  Average messages per file: {avg_messages:.1f}")
        
        print(f"\nGrade statistics:")
        print(f"  With grade: {self.stats['with_grade']}")
        print(f"  Without grade: {self.stats['without_grade']}")
        
        if self.stats['success'] > 0:
            with_grade_pct = self.stats['with_grade'] / self.stats['success'] * 100
            print(f"  With grade percentage: {with_grade_pct:.1f}%")
        
        print(f"\nOutput directory: {self.output_dir.absolute()}")
        print("=" * 60)
    
    def run(self):
        """执行完整的处理流程"""
        try:
            logger.info(f"Starting dialogue extraction for role: {self.target_role}")
            
            # 批量处理
            self.process_batch()
            
            # 打印统计
            self.print_summary()
            
        except Exception as e:
            logger.error(f"Error in processing: {e}", exc_info=True)
            raise


def main():
    """主函数"""
    # 获取项目根目录
    project_root = Path(__file__).parent.parent
    config_path = project_root / "config.yaml"
    
    # 创建处理器并运行
    processor = DialogueProcessor(str(config_path))
    processor.run()


if __name__ == "__main__":
    main()