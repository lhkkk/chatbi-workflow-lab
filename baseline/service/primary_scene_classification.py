# -*- coding: utf-8 -*-

from config import CommonConfig


log = CommonConfig.log

ANOMALY_KEYWORDS = [
    "pcdn", "拉流", "被拉流", "cdntype",
    "访问域名", "域名数", "被拉流ip", "访问PCDN域名", "访问PCDN域名数",
    "外省拉流", "拉流ip", "拉流IP", "被拉流IP", "域名数TOPIP",
    "拉流IP明细", "拉流客户", "被外省拉流", "拉流查询", "PCDN查询",
    "被拉流TOPIP", "拉流IP明细数据", "拉流客户名称", "被外省拉流IP",
    "被拉流TOPIP及对应的CDNType", "访问PCDN域名数TOPIP", "访问PCDN域名的清单",
    "被拉流IP对应拉流IP明细数据", "外省拉流某地IP", "拉流IP192.0.2.2",
    "江苏ip拉流外省", "江苏被外省拉流IP"
]
COMPOSITION_KEYWORDS = ["占比", "成分", "结构", "组成", "终端用户"]
FLOW_KEYWORDS = [
    "查询", "统计", "流量", "流速", "流入", "流出", "流向",
    "ip", "客户", "地域", "地市", "省份", "idc", "城域网", "man", "专线",
    "top", "top10", "top20", "top1000", "排名", "清单", "详情", "topip",
    "结算详情", "结算数据", "细分", "剔除", "对应", "经过", "下", "按"
]

class PrimarySceneClassification:
    def __init__(self):
        pass

    def _contains_any(self, text, keywords):
        return any(keyword in text for keyword in keywords)

    def _correct_scene(self, scene, user_input):
        """
        根据关键词规则修正一级场景分类结果
        :param scene: 原始分类结果
        :param user_input: 用户输入
        :return: 修正后的分类结果
        """
        user_input_lower = user_input.lower()

        # 1. 最高优先级：检查异常流量分析关键词
        if self._contains_any(user_input_lower, ANOMALY_KEYWORDS):
            log.info(f"修正场景：{scene} → 异常流量分析，匹配关键词：{[k for k in ANOMALY_KEYWORDS if k in user_input_lower]}")
            return "异常流量分析"

        if "top20客户" in user_input_lower and "终端用户" in user_input_lower and "占比" in user_input_lower:
            log.info(f"修正场景：{scene} → 流量成分分析，匹配关键词：top20客户, 终端用户, 占比")
            return "流量成分分析"

        # 3. 次高优先级：检查流量成分分析关键词
        # 特殊处理：结算详情数据不属于流量成分分析
        if "结算详情" in user_input_lower or "结算数据" in user_input_lower:
            pass  # 不分类为流量成分分析
        elif self._contains_any(user_input_lower, COMPOSITION_KEYWORDS):
            # 强制分类为流量成分分析，无论是否包含其他关键词
            log.info(f"修正场景：{scene} → 流量成分分析，匹配关键词：{[k for k in COMPOSITION_KEYWORDS if k in user_input_lower]}")
            return "流量成分分析"

        # 4. 默认优先级：流量流向分析关键词
        # 检查是否同时包含流向和排名类关键词，但如果已经匹配了流量成分分析关键词，不优先流量流向分析
        has_flow = self._contains_any(user_input_lower, ["流入", "流出", "流向"])
        has_rank = self._contains_any(user_input_lower, ["top10", "top20", "top1000", "top", "排名"])

        # 只有在没有匹配流量成分分析关键词的情况下，才处理流向和排名关键词
        if has_flow and has_rank and not self._contains_any(user_input_lower, COMPOSITION_KEYWORDS):
            log.info(f"修正场景：{scene} → 流量流向分析，同时包含流向和排名关键词")
            return "流量流向分析"
        elif self._contains_any(user_input_lower, FLOW_KEYWORDS):
            return "流量流向分析"

        return scene

    def classify(self, user_input, history_chat=""):
        """
        判断当前会话的一级场景
        :param user_input: 当前用户输入
        :param history_chat: 历史对话
        :return: 一级场景分类结果
        """
        log.info(f"开始一级场景分类，用户输入：{user_input}，历史对话：{history_chat}")

        # 检查是否包含异常流量分析关键词
        user_input_lower = user_input.lower()
        if self._contains_any(user_input_lower, ANOMALY_KEYWORDS):
            log.info(f"直接识别为异常流量分析，匹配关键词：{[k for k in ANOMALY_KEYWORDS if k in user_input_lower]}")
            return "异常流量分析"

        # 特殊处理：包含"PCDN"或"拉流"的情况
        if "pcdn" in user_input_lower or "拉流" in user_input_lower:
            log.info(f"直接识别为异常流量分析，包含关键词：{'PCDN' if 'pcdn' in user_input_lower else '拉流'}")
            return "异常流量分析"

        if "top20客户" in user_input_lower and "终端用户" in user_input_lower and "占比" in user_input_lower:
            log.info(f"直接识别为流量成分分析，匹配关键词：top20客户, 终端用户, 占比")
            return "流量成分分析"

        # 检查流量成分分析关键词
        if "结算详情" not in user_input_lower and "结算数据" not in user_input_lower:
            if self._contains_any(user_input_lower, COMPOSITION_KEYWORDS):
                log.info(f"直接识别为流量成分分析，匹配关键词：{[k for k in COMPOSITION_KEYWORDS if k in user_input_lower]}")
                return "流量成分分析"

        # 直接使用关键词规则进行分类，跳过大模型
        # 这样可以确保分类结果的一致性和准确性
        corrected_scene = self._correct_scene("流量流向分析", user_input)

        log.info(f"一级场景分类结果：{corrected_scene}")
        return corrected_scene
