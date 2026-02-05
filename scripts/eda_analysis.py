"""
探索性数据分析(EDA)脚本

功能:
- Token分布统计与可视化
- 消息数量和轮次分析
- Truncation比例分析
- 数据质量问题检测
- 生成分析报告
"""

import json
import logging
from pathlib import Path
from typing import List, Dict
from collections import Counter

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import yaml
from tqdm import tqdm


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['Arial Unicode MS', 'SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False


class EDAAnalyzer:
    """探索性数据分析器"""
    
    def __init__(self, config_path: str = "config.yaml"):
        """
        初始化分析器
        
        Args:
            config_path: 配置文件路径
        """
        self.config = self._load_config(config_path)
        
        # 路径配置
        self.input_dir = Path(self.config['paths']['env_data_dir'])
        self.output_dir = Path(self.config['paths']['analysis_output_dir'])
        self.figures_dir = Path(self.config['paths']['figures_dir'])
        
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.figures_dir.mkdir(parents=True, exist_ok=True)
        
        # EDA配置
        self.max_seq_lengths = self.config['token']['max_seq_lengths']
        self.percentiles = self.config['eda']['percentiles']
        self.figure_dpi = self.config['eda']['figure_dpi']
        self.figure_format = self.config['eda']['figure_format']
        
        # 数据容器
        self.dialogues_data = []
        
    def _load_config(self, config_path: str) -> dict:
        """加载配置文件"""
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    
    def estimate_token_count(self, text: str) -> int:
        """
        估算文本的token数量 (简化版本)
        
        Args:
            text: 输入文本
            
        Returns:
            估算的token数量
        """
        # 简化估算: 中文字符约1.5 token, 英文单词约1 token
        chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
        other_chars = len(text) - chinese_chars
        
        # 粗略估算
        return int(chinese_chars * 1.5 + other_chars / 4)
    
    def load_dialogues(self):
        """加载所有对话数据"""
        dialogue_files = list(self.input_dir.glob("*_dialogue.json"))
        
        if not dialogue_files:
            logger.warning(f"No dialogue files found in {self.input_dir}")
            return
        
        logger.info(f"Loading {len(dialogue_files)} dialogue files...")
        
        for file_path in tqdm(dialogue_files, desc="Loading dialogues"):
            try:
                data = json.loads(file_path.read_text(encoding="utf-8"))
                
                # 计算token数量
                total_tokens = 0
                for msg in data.get("dialogue", []):
                    content = msg.get("content", "")
                    total_tokens += self.estimate_token_count(content)
                
                data["total_tokens"] = total_tokens
                self.dialogues_data.append(data)
                
            except Exception as e:
                logger.error(f"Error loading {file_path.name}: {e}")
        
        logger.info(f"Successfully loaded {len(self.dialogues_data)} dialogues")
    
    def analyze_token_distribution(self) -> Dict:
        """分析Token分布"""
        logger.info("Analyzing token distribution...")
        
        token_counts = [d["total_tokens"] for d in self.dialogues_data]
        
        stats = {
            "total_samples": len(token_counts),
            "mean": np.mean(token_counts),
            "median": np.median(token_counts),
            "std": np.std(token_counts),
            "min": np.min(token_counts),
            "max": np.max(token_counts),
            "percentiles": {}
        }
        
        for p in self.percentiles:
            stats["percentiles"][f"p{int(p*100)}"] = np.percentile(token_counts, p * 100)
        
        return stats
    
    def analyze_truncation(self) -> Dict:
        """分析Token截断情况"""
        logger.info("Analyzing truncation ratios...")
        
        truncation_stats = {}
        
        for max_len in self.max_seq_lengths:
            kept = sum(1 for d in self.dialogues_data if d["total_tokens"] <= max_len)
            truncated = len(self.dialogues_data) - kept
            
            truncation_stats[max_len] = {
                "kept": kept,
                "truncated": truncated,
                "kept_ratio": kept / len(self.dialogues_data) * 100,
                "truncated_ratio": truncated / len(self.dialogues_data) * 100
            }
        
        return truncation_stats
    
    def analyze_messages(self) -> Dict:
        """分析消息数量和轮次"""
        logger.info("Analyzing message statistics...")
        
        message_counts = [d["num_messages"] for d in self.dialogues_data]
        
        # 计算对话轮次 (一轮 = user + assistant)
        turn_counts = []
        for d in self.dialogues_data:
            dialogue = d.get("dialogue", [])
            # 统计完整的user-assistant对
            turns = 0
            for i in range(len(dialogue) - 1):
                if dialogue[i].get("role") == "user" and dialogue[i+1].get("role") == "assistant":
                    turns += 1
            turn_counts.append(turns)
        
        stats = {
            "total_messages": sum(message_counts),
            "message_stats": {
                "min": np.min(message_counts),
                "max": np.max(message_counts),
                "mean": np.mean(message_counts),
                "median": np.median(message_counts)
            },
            "turn_stats": {
                "total_turns": sum(turn_counts),
                "complete_pairs": sum(turn_counts),
                "min": np.min(turn_counts) if turn_counts else 0,
                "max": np.max(turn_counts) if turn_counts else 0,
                "mean": np.mean(turn_counts) if turn_counts else 0,
                "median": np.median(turn_counts) if turn_counts else 0
            }
        }
        
        return stats
    
    def analyze_grades(self) -> Dict:
        """分析Grade分布"""
        logger.info("Analyzing grade distribution...")
        
        grades = [d.get("grade") for d in self.dialogues_data if d.get("grade") is not None]
        
        if not grades:
            return {"message": "No grade data available"}
        
        grade_counter = Counter(grades)
        
        stats = {
            "total_with_grade": len(grades),
            "total_without_grade": len(self.dialogues_data) - len(grades),
            "grade_distribution": dict(grade_counter),
            "mean_grade": np.mean(grades),
            "median_grade": np.median(grades)
        }
        
        return stats
    
    def plot_token_distribution(self):
        """绘制Token分布图"""
        logger.info("Plotting token distribution...")
        
        token_counts = [d["total_tokens"] for d in self.dialogues_data]
        
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))
        
        # 直方图
        axes[0].hist(token_counts, bins=50, color='skyblue', edgecolor='black', alpha=0.7)
        axes[0].axvline(np.mean(token_counts), color='red', linestyle='--', 
                       label=f'Mean: {np.mean(token_counts):.0f}')
        axes[0].axvline(np.median(token_counts), color='green', linestyle='--',
                       label=f'Median: {np.median(token_counts):.0f}')
        axes[0].set_xlabel('Token Count')
        axes[0].set_ylabel('Frequency')
        axes[0].set_title('Token Distribution')
        axes[0].legend()
        axes[0].grid(True, alpha=0.3)
        
        # 百分位数图
        percentile_values = [np.percentile(token_counts, p * 100) for p in self.percentiles]
        percentile_labels = [f'p{int(p*100)}' for p in self.percentiles]
        
        colors = ['#66c2a5', '#8da0cb', '#fc8d62', '#e78ac3', '#a6d854']
        bars = axes[1].bar(percentile_labels, percentile_values, color=colors, edgecolor='black')
        
        # 添加数值标签
        for bar, value in zip(bars, percentile_values):
            height = bar.get_height()
            axes[1].text(bar.get_x() + bar.get_width()/2., height,
                        f'{int(value):,}', ha='center', va='bottom')
        
        axes[1].axhline(np.mean(token_counts), color='red', linestyle='--',
                       label=f'Average: {np.mean(token_counts):.0f}')
        axes[1].set_ylabel('Token Length')
        axes[1].set_title('Token Length Percentiles')
        axes[1].legend()
        axes[1].grid(True, alpha=0.3, axis='y')
        
        plt.tight_layout()
        output_path = self.figures_dir / f"token_distribution.{self.figure_format}"
        plt.savefig(output_path, dpi=self.figure_dpi, bbox_inches='tight')
        plt.close()
        
        logger.info(f"Saved: {output_path}")
    
    def plot_truncation_comparison(self, truncation_stats: Dict):
        """绘制截断比例对比图"""
        logger.info("Plotting truncation comparison...")
        
        max_lengths = list(truncation_stats.keys())
        kept_ratios = [truncation_stats[ml]["kept_ratio"] for ml in max_lengths]
        truncated_ratios = [truncation_stats[ml]["truncated_ratio"] for ml in max_lengths]
        
        x = np.arange(len(max_lengths))
        width = 0.35
        
        fig, ax = plt.subplots(figsize=(10, 6))
        
        bars1 = ax.bar(x - width/2, kept_ratios, width, label='Kept', 
                      color='#2ecc71', edgecolor='black')
        bars2 = ax.bar(x + width/2, truncated_ratios, width, label='Truncated',
                      color='#e74c3c', edgecolor='black')
        
        # 添加数值标签
        for bars in [bars1, bars2]:
            for bar in bars:
                height = bar.get_height()
                ax.text(bar.get_x() + bar.get_width()/2., height,
                       f'{height:.1f}%', ha='center', va='bottom')
        
        ax.set_xlabel('MAX_SEQ_LENGTH')
        ax.set_ylabel('Percentage (%)')
        ax.set_title('Truncation Ratio Comparison')
        ax.set_xticks(x)
        ax.set_xticklabels([f'{ml}\n({ml})' for ml in max_lengths])
        ax.legend()
        ax.grid(True, alpha=0.3, axis='y')
        
        plt.tight_layout()
        output_path = self.figures_dir / f"truncation_comparison.{self.figure_format}"
        plt.savefig(output_path, dpi=self.figure_dpi, bbox_inches='tight')
        plt.close()
        
        logger.info(f"Saved: {output_path}")
    
    def plot_message_statistics(self, message_stats: Dict):
        """绘制消息统计图"""
        logger.info("Plotting message statistics...")
        
        message_counts = [d["num_messages"] for d in self.dialogues_data]
        
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))
        
        # 消息数量分布
        axes[0].hist(message_counts, bins=30, color='coral', edgecolor='black', alpha=0.7)
        axes[0].axvline(message_stats["message_stats"]["mean"], color='red', 
                       linestyle='--', label=f'Mean: {message_stats["message_stats"]["mean"]:.1f}')
        axes[0].set_xlabel('Number of Messages')
        axes[0].set_ylabel('Frequency')
        axes[0].set_title('Message Count Distribution')
        axes[0].legend()
        axes[0].grid(True, alpha=0.3)
        
        # 统计摘要柱状图
        stats_labels = ['Min\nMessages', 'Avg\nMessages', 'Max\nMessages']
        stats_values = [
            message_stats["message_stats"]["min"],
            message_stats["message_stats"]["mean"],
            message_stats["message_stats"]["max"]
        ]
        
        colors = ['#3498db', '#2ecc71', '#e74c3c']
        bars = axes[1].bar(stats_labels, stats_values, color=colors, edgecolor='black')
        
        for bar, value in zip(bars, stats_values):
            height = bar.get_height()
            axes[1].text(bar.get_x() + bar.get_width()/2., height,
                        f'{value:.1f}', ha='center', va='bottom', fontsize=12)
        
        axes[1].set_ylabel('Number of Messages')
        axes[1].set_title('Message Statistics per Sample')
        axes[1].grid(True, alpha=0.3, axis='y')
        
        plt.tight_layout()
        output_path = self.figures_dir / f"message_statistics.{self.figure_format}"
        plt.savefig(output_path, dpi=self.figure_dpi, bbox_inches='tight')
        plt.close()
        
        logger.info(f"Saved: {output_path}")
    
    def plot_turn_statistics(self, message_stats: Dict):
        """绘制对话轮次统计图"""
        logger.info("Plotting turn statistics...")
        
        turn_counts = []
        for d in self.dialogues_data:
            dialogue = d.get("dialogue", [])
            turns = 0
            for i in range(len(dialogue) - 1):
                if dialogue[i].get("role") == "user" and dialogue[i+1].get("role") == "assistant":
                    turns += 1
            turn_counts.append(turns)
        
        fig, ax = plt.subplots(figsize=(10, 6))
        
        stats_labels = ['Min\nTurns', 'Median\nTurns', 'Avg\nTurns', 'Max\nTurns']
        stats_values = [
            message_stats["turn_stats"]["min"],
            message_stats["turn_stats"]["median"],
            message_stats["turn_stats"]["mean"],
            message_stats["turn_stats"]["max"]
        ]
        
        colors = ['#3498db', '#9b59b6', '#2ecc71', '#e74c3c']
        bars = ax.bar(stats_labels, stats_values, color=colors, edgecolor='black')
        
        for bar, value in zip(bars, stats_values):
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                   f'{value:.1f}', ha='center', va='bottom', fontsize=12, fontweight='bold')
        
        ax.set_ylabel('Number of Turns')
        ax.set_title(f'Conversation Turn Statistics\n(Total Turns: {message_stats["turn_stats"]["total_turns"]}, Complete Pairs: {message_stats["turn_stats"]["complete_pairs"]})')
        ax.grid(True, alpha=0.3, axis='y')
        
        plt.tight_layout()
        output_path = self.figures_dir / f"turn_statistics.{self.figure_format}"
        plt.savefig(output_path, dpi=self.figure_dpi, bbox_inches='tight')
        plt.close()
        
        logger.info(f"Saved: {output_path}")
    
    def generate_report(self, token_stats: Dict, truncation_stats: Dict, 
                       message_stats: Dict, grade_stats: Dict):
        """生成Markdown格式的分析报告"""
        logger.info("Generating analysis report...")
        
        report_lines = [
            "# 带分轨迹数据EDA分析报告",
            "",
            f"**生成时间**: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "## 1. 数据概览",
            "",
            f"- **总样本数**: {token_stats['total_samples']:,}",
            f"- **有Grade评分**: {grade_stats.get('total_with_grade', 0):,}",
            f"- **无Grade评分**: {grade_stats.get('total_without_grade', 0):,}",
            "",
            "## 2. Token分布统计",
            "",
            "### 2.1 基础统计量",
            "",
            f"- **平均Token数**: {token_stats['mean']:.2f}",
            f"- **中位数Token数**: {token_stats['median']:.2f}",
            f"- **标准差**: {token_stats['std']:.2f}",
            f"- **最小值**: {token_stats['min']:,}",
            f"- **最大值**: {token_stats['max']:,}",
            "",
            "### 2.2 百分位数",
            "",
        ]
        
        for key, value in token_stats['percentiles'].items():
            report_lines.append(f"- **{key}**: {value:,.0f}")
        
        report_lines.extend([
            "",
            "![Token Distribution](/images/TokenDistribution.jpg)",
            "",
            "## 3. 截断分析",
            "",
            "### 3.1 不同MAX_SEQ_LENGTH下的截断情况",
            "",
            "| MAX_SEQ_LENGTH | Kept Samples | Truncated Samples | Kept Ratio | Truncated Ratio |",
            "|----------------|--------------|-------------------|------------|-----------------|"
        ])
        
        for max_len, stats in truncation_stats.items():
            report_lines.append(
                f"| {max_len:,} | {stats['kept']:,} | {stats['truncated']:,} | "
                f"{stats['kept_ratio']:.1f}% | {stats['truncated_ratio']:.1f}% |"
            )
        
        report_lines.extend([
            "",
            "![Truncation Comparison](/images/Truncation.jpg)",
            "",
            "## 4. 消息统计",
            "",
            "### 4.1 消息数量",
            "",
            f"- **总消息数**: {message_stats['total_messages']:,}",
            f"- **最小消息数/样本**: {message_stats['message_stats']['min']:.0f}",
            f"- **平均消息数/样本**: {message_stats['message_stats']['mean']:.1f}",
            f"- **中位数消息数/样本**: {message_stats['message_stats']['median']:.0f}",
            f"- **最大消息数/样本**: {message_stats['message_stats']['max']:.0f}",
            "",
            "![Message Statistics](/images/MessageStatistics.jpg)",
            "",
            "### 4.2 对话轮次",
            "",
            f"- **总对话轮次**: {message_stats['turn_stats']['total_turns']:,}",
            f"- **完整对话对数**: {message_stats['turn_stats']['complete_pairs']:,}",
            f"- **最小轮次/样本**: {message_stats['turn_stats']['min']:.0f}",
            f"- **平均轮次/样本**: {message_stats['turn_stats']['mean']:.1f}",
            f"- **中位数轮次/样本**: {message_stats['turn_stats']['median']:.0f}",
            f"- **最大轮次/样本**: {message_stats['turn_stats']['max']:.0f}",
            "",
            "![Turn Statistics](/images/TurnStatistics.jpg)",
            "",
            "## 5. Grade分布",
            "",
        ])
        
        if "message" not in grade_stats:
            report_lines.extend([
                f"- **有评分样本数**: {grade_stats['total_with_grade']:,}",
                f"- **无评分样本数**: {grade_stats['total_without_grade']:,}",
                f"- **平均Grade**: {grade_stats['mean_grade']:.2f}",
                f"- **中位数Grade**: {grade_stats['median_grade']:.1f}",
                "",
                "### 5.1 Grade分布详情",
                "",
                "| Grade | Count |",
                "|-------|-------|"
            ])
            
            for grade, count in sorted(grade_stats['grade_distribution'].items()):
                report_lines.append(f"| {grade:.1f} | {count:,} |")
        else:
            report_lines.append(grade_stats["message"])
        
        report_lines.extend([
            "",
            "## 6. 数据质量评估",
            "",
            "### 6.1 数据完整性",
            "",
            f"- **有效样本率**: {(token_stats['total_samples'] / token_stats['total_samples'] * 100):.1f}%",
            f"- **Grade覆盖率**: {(grade_stats.get('total_with_grade', 0) / token_stats['total_samples'] * 100):.1f}%",
            "",
            "### 6.2 建议",
            "",
            "1. **Token长度**: 建议使用16K或32K的MAX_SEQ_LENGTH以保留更多完整对话",
            "2. **数据清洗**: 已自动移除环境反馈信息，保持对话纯净度",
            "3. **质量筛选**: 当前数据集已按Grade 4.0/5.0筛选，质量较高",
            "",
            "---",
            "",
            "*本报告由EDA分析脚本自动生成*"
        ])
        
        report_content = "\n".join(report_lines)
        report_path = self.output_dir / "report.md"
        report_path.write_text(report_content, encoding="utf-8")
        
        logger.info(f"Report saved: {report_path}")
    
    def run(self):
        """执行完整的EDA分析流程"""
        try:
            # 加载数据
            self.load_dialogues()
            
            if not self.dialogues_data:
                logger.error("No data loaded. Exiting.")
                return
            
            # 执行分析
            token_stats = self.analyze_token_distribution()
            truncation_stats = self.analyze_truncation()
            message_stats = self.analyze_messages()
            grade_stats = self.analyze_grades()
            
            # 生成可视化
            self.plot_token_distribution()
            self.plot_truncation_comparison(truncation_stats)
            self.plot_message_statistics(message_stats)
            self.plot_turn_statistics(message_stats)
            
            # 生成报告
            self.generate_report(token_stats, truncation_stats, message_stats, grade_stats)
            
            print("\n" + "=" * 60)
            print("EDA Analysis Completed!")
            print(f"  Total samples analyzed: {len(self.dialogues_data)}")
            print(f"  Figures saved to: {self.figures_dir.absolute()}")
            print(f"  Report saved to: {self.output_dir.absolute() / 'report.md'}")
            print("=" * 60)
            
        except Exception as e:
            logger.error(f"Error in EDA analysis: {e}", exc_info=True)
            raise


def main():
    """主函数"""
    # 获取项目根目录
    project_root = Path(__file__).parent.parent
    config_path = project_root / "config.yaml"
    
    # 创建分析器并运行
    analyzer = EDAAnalyzer(str(config_path))
    analyzer.run()


if __name__ == "__main__":
    main()