/*
 Navicat Premium Dump SQL

 Source Server         : fastapi
 Source Server Type    : MySQL
 Source Server Version : 90200 (9.2.0)
 Source Host           : localhost:3306
 Source Schema         : news_app_agent

 Target Server Type    : MySQL
 Target Server Version : 90200 (9.2.0)
 File Encoding         : 65001

 Date: 17/05/2026 19:18:17
*/

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------
-- Table structure for agent_draft
-- ----------------------------
DROP TABLE IF EXISTS `agent_draft`;
CREATE TABLE `agent_draft`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `draft_id` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'Public draft id',
  `user_id` int UNSIGNED NOT NULL COMMENT 'Owner user id',
  `agent_session_id` int UNSIGNED NOT NULL COMMENT 'Bound agent session id',
  `title` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT 'Draft title',
  `description` varchar(500) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT 'Draft description',
  `content` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'Draft content',
  `image` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT 'Draft cover image url',
  `category_id` int UNSIGNED NULL DEFAULT NULL COMMENT 'Draft category id',
  `status` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'drafting/pending_publish/published/discarded',
  `version` int UNSIGNED NOT NULL COMMENT 'Draft version',
  `source_mode` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT 'user_material/rewrite_existing/template_only',
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  `source_news_id` int UNSIGNED NULL DEFAULT NULL COMMENT 'Source published news id when editing existing content',
  `source_news_title` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT 'Source published news title when editing existing content',
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `uk_agent_draft_draft_id`(`draft_id` ASC) USING BTREE,
  UNIQUE INDEX `uk_agent_draft_agent_session_id`(`agent_session_id` ASC) USING BTREE,
  INDEX `idx_agent_draft_session_id`(`agent_session_id` ASC) USING BTREE,
  INDEX `idx_agent_draft_status`(`status` ASC) USING BTREE,
  INDEX `idx_agent_draft_user_id`(`user_id` ASC) USING BTREE,
  CONSTRAINT `agent_draft_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `agent_draft_ibfk_2` FOREIGN KEY (`agent_session_id`) REFERENCES `agent_session` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 44 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Table structure for agent_message
-- ----------------------------
DROP TABLE IF EXISTS `agent_message`;
CREATE TABLE `agent_message`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `agent_session_id` int UNSIGNED NOT NULL COMMENT '关联的AgentSession主键',
  `role` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '消息角色',
  `content` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '消息内容',
  `message_order` int NOT NULL COMMENT '消息顺序',
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `uk_agent_message_order`(`agent_session_id` ASC, `message_order` ASC) USING BTREE,
  INDEX `idx_agent_message_agent_session_id`(`agent_session_id` ASC) USING BTREE,
  CONSTRAINT `agent_message_ibfk_1` FOREIGN KEY (`agent_session_id`) REFERENCES `agent_session` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 2499 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Table structure for agent_pending_action
-- ----------------------------
DROP TABLE IF EXISTS `agent_pending_action`;
CREATE TABLE `agent_pending_action`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `action_id` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '对外暴露的动作ID',
  `user_id` int UNSIGNED NOT NULL COMMENT '动作所属用户ID',
  `agent_session_id` int UNSIGNED NOT NULL COMMENT '关联会话主键ID',
  `tool_name` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '目标工具名',
  `arguments_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '工具参数JSON',
  `status` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'pending/executed/cancelled/expired',
  `confirmation_message` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '确认提示文案',
  `created_at` datetime NOT NULL,
  `confirmed_at` datetime NULL DEFAULT NULL,
  `cancelled_at` datetime NULL DEFAULT NULL,
  `executed_at` datetime NULL DEFAULT NULL,
  `executing_at` datetime NULL DEFAULT NULL,
  `failed_at` datetime NULL DEFAULT NULL,
  `error_message` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT '执行失败错误信息',
  `execution_result_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT '执行结果JSON快照',
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `action_id`(`action_id` ASC) USING BTREE,
  INDEX `idx_agent_pending_action_public_action_id`(`action_id` ASC) USING BTREE,
  INDEX `idx_agent_pending_action_session_id`(`agent_session_id` ASC) USING BTREE,
  INDEX `idx_agent_pending_action_status`(`status` ASC) USING BTREE,
  INDEX `idx_agent_pending_action_user_id`(`user_id` ASC) USING BTREE,
  CONSTRAINT `agent_pending_action_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `agent_pending_action_ibfk_2` FOREIGN KEY (`agent_session_id`) REFERENCES `agent_session` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 102 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Table structure for agent_session
-- ----------------------------
DROP TABLE IF EXISTS `agent_session`;
CREATE TABLE `agent_session`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `session_id` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '对外暴露的会话ID',
  `user_id` int UNSIGNED NULL DEFAULT NULL COMMENT '会话所属用户ID，匿名会话可为空',
  `title` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT '新会话' COMMENT '会话标题',
  `summary` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '当前会话摘要',
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  `summarized_message_count` int NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `uk_agent_session_session_id`(`session_id` ASC) USING BTREE,
  INDEX `idx_agent_session_user_id`(`user_id` ASC) USING BTREE,
  INDEX `idx_agent_session_session_id`(`session_id` ASC) USING BTREE,
  INDEX `idx_agent_session_updated_at`(`updated_at` ASC) USING BTREE,
  CONSTRAINT `agent_session_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 80 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Table structure for agent_task_artifact
-- ----------------------------
DROP TABLE IF EXISTS `agent_task_artifact`;
CREATE TABLE `agent_task_artifact`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `task_run_id` int UNSIGNED NOT NULL COMMENT '所属复杂任务运行主键',
  `node_id` int UNSIGNED NOT NULL COMMENT '所属任务节点主键',
  `artifact_key` varchar(80) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'artifact业务key',
  `artifact_type` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'artifact类型',
  `title` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT 'artifact标题',
  `content_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'artifact内容JSON',
  `summary` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'artifact摘要',
  `version` int UNSIGNED NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `idx_agent_task_artifact_type`(`artifact_type` ASC) USING BTREE,
  INDEX `idx_agent_task_artifact_node_id`(`node_id` ASC) USING BTREE,
  INDEX `idx_agent_task_artifact_created_at`(`created_at` ASC) USING BTREE,
  INDEX `idx_agent_task_artifact_task_run_id`(`task_run_id` ASC) USING BTREE,
  CONSTRAINT `agent_task_artifact_ibfk_1` FOREIGN KEY (`task_run_id`) REFERENCES `agent_task_run` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `agent_task_artifact_ibfk_2` FOREIGN KEY (`node_id`) REFERENCES `agent_task_node` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 579 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Table structure for agent_task_node
-- ----------------------------
DROP TABLE IF EXISTS `agent_task_node`;
CREATE TABLE `agent_task_node`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `task_run_id` int UNSIGNED NOT NULL COMMENT '所属复杂任务运行主键',
  `parent_node_id` int UNSIGNED NULL DEFAULT NULL COMMENT '父节点主键，可为空',
  `superseded_by_node_id` int UNSIGNED NULL DEFAULT NULL COMMENT 'Replacement node id',
  `node_key` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '任务节点业务ID，如 t1',
  `node_type` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '任务节点类型',
  `strategy` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT '通用任务原语策略',
  `objective` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '任务节点目标',
  `status` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'pending/running/succeeded/failed/blocked/cancelled',
  `dispatch_status` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'queued' COMMENT 'queued/dispatched/completed/failed',
  `dependencies_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT '依赖节点key列表JSON',
  `execution_mode` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'serial/parallel',
  `assigned_worker` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT '执行worker名称',
  `worker_type` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT 'Worker type',
  `worker_run_id` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT 'Worker run id',
  `expected_output` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT '期望输出类型',
  `artifact_refs_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'artifact引用JSON',
  `retry_policy_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT '重试策略JSON',
  `input_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT '输入JSON',
  `output_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT '输出JSON',
  `observation_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'Observation JSON',
  `retry_count` int UNSIGNED NOT NULL,
  `failure_type` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT 'retryable/replaceable/degradable/fatal',
  `error_message` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT '节点失败错误信息',
  `created_at` datetime NOT NULL,
  `started_at` datetime NULL DEFAULT NULL,
  `finished_at` datetime NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `uk_agent_task_node_key`(`task_run_id` ASC, `node_key` ASC) USING BTREE,
  INDEX `parent_node_id`(`parent_node_id` ASC) USING BTREE,
  INDEX `idx_agent_task_node_node_type`(`node_type` ASC) USING BTREE,
  INDEX `idx_agent_task_node_task_run_id`(`task_run_id` ASC) USING BTREE,
  INDEX `idx_agent_task_node_status`(`status` ASC) USING BTREE,
  CONSTRAINT `agent_task_node_ibfk_1` FOREIGN KEY (`task_run_id`) REFERENCES `agent_task_run` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `agent_task_node_ibfk_2` FOREIGN KEY (`parent_node_id`) REFERENCES `agent_task_node` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 41 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Table structure for agent_task_replan_log
-- ----------------------------
DROP TABLE IF EXISTS `agent_task_replan_log`;
CREATE TABLE `agent_task_replan_log`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `task_run_id` int UNSIGNED NOT NULL,
  `trigger_node_id` int UNSIGNED NOT NULL,
  `status` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'started/applied/rejected/failed',
  `observation_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'Observation JSON',
  `planner_input_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'Replan input JSON',
  `planner_output_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'Replan output JSON',
  `applied_patch_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'Applied patch JSON',
  `error_message` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'Failure message',
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `idx_agent_task_replan_log_status`(`status` ASC) USING BTREE,
  INDEX `idx_agent_task_replan_log_task_run_id`(`task_run_id` ASC) USING BTREE,
  INDEX `idx_agent_task_replan_log_trigger_node_id`(`trigger_node_id` ASC) USING BTREE,
  INDEX `idx_agent_task_replan_log_created_at`(`created_at` ASC) USING BTREE,
  CONSTRAINT `agent_task_replan_log_ibfk_1` FOREIGN KEY (`task_run_id`) REFERENCES `agent_task_run` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `agent_task_replan_log_ibfk_2` FOREIGN KEY (`trigger_node_id`) REFERENCES `agent_task_node` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Table structure for agent_task_run
-- ----------------------------
DROP TABLE IF EXISTS `agent_task_run`;
CREATE TABLE `agent_task_run`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `run_id` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '复杂任务运行ID',
  `session_id` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '对外会话ID',
  `user_id` int UNSIGNED NULL DEFAULT NULL COMMENT '当前用户ID',
  `run_type` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '任务运行类型',
  `status` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'planning/running/succeeded/failed/cancelled',
  `user_goal` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '用户原始目标',
  `normalized_goal_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT '归一化任务目标JSON',
  `planner_input_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'planner输入JSON',
  `planner_output_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'planner输出JSON',
  `final_result_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT '最终结果JSON',
  `last_observation_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'Last observation JSON',
  `supervisor_state_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'Supervisor state JSON',
  `degraded_reason` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'Degraded delivery reason',
  `replan_count` int UNSIGNED NOT NULL DEFAULT 0 COMMENT 'Replan count',
  `active_worker_count` int UNSIGNED NOT NULL DEFAULT 0 COMMENT 'Active worker count',
  `error_message` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT '失败错误信息',
  `created_at` datetime NOT NULL,
  `started_at` datetime NULL DEFAULT NULL,
  `finished_at` datetime NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `run_id`(`run_id` ASC) USING BTREE,
  INDEX `idx_agent_task_run_created_at`(`created_at` ASC) USING BTREE,
  INDEX `idx_agent_task_run_run_id`(`run_id` ASC) USING BTREE,
  INDEX `idx_agent_task_run_status`(`status` ASC) USING BTREE,
  INDEX `idx_agent_task_run_user_id`(`user_id` ASC) USING BTREE,
  INDEX `idx_agent_task_run_session_id`(`session_id` ASC) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 13 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Table structure for agent_tool_call_log
-- ----------------------------
DROP TABLE IF EXISTS `agent_tool_call_log`;
CREATE TABLE `agent_tool_call_log`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `session_id` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '对外会话ID',
  `user_id` int UNSIGNED NULL DEFAULT NULL COMMENT '当前用户ID',
  `run_id` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '单次Agent运行ID',
  `step_no` int UNSIGNED NOT NULL COMMENT 'ReAct步骤号',
  `tool_call_id` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '模型输出的工具调用ID',
  `tool_name` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '工具名称',
  `tool_arguments_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT '工具参数JSON',
  `status` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'started/success/failed/confirmation_required',
  `result_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT '工具结果JSON',
  `error_message` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT '工具执行错误信息',
  `llm_intent` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT '当前模型意图',
  `provider` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT '模型提供方',
  `message_preview` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT '用户消息摘要',
  `duration_ms` int UNSIGNED NULL DEFAULT NULL COMMENT '工具执行耗时ms',
  `created_at` datetime NOT NULL,
  `finished_at` datetime NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `idx_agent_tool_call_log_created_at`(`created_at` ASC) USING BTREE,
  INDEX `idx_agent_tool_call_log_status`(`status` ASC) USING BTREE,
  INDEX `idx_agent_tool_call_log_session_id`(`session_id` ASC) USING BTREE,
  INDEX `idx_agent_tool_call_log_run_id`(`run_id` ASC) USING BTREE,
  INDEX `idx_agent_tool_call_log_tool_name`(`tool_name` ASC) USING BTREE,
  INDEX `idx_agent_tool_call_log_user_id`(`user_id` ASC) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 610 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Table structure for agent_worker_run_log
-- ----------------------------
DROP TABLE IF EXISTS `agent_worker_run_log`;
CREATE TABLE `agent_worker_run_log`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `worker_run_id` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'Worker run id',
  `task_run_id` int UNSIGNED NOT NULL,
  `task_node_id` int UNSIGNED NOT NULL,
  `worker_type` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'Worker type',
  `status` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'running/succeeded/failed',
  `input_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'Worker input JSON',
  `output_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'Worker output JSON',
  `observation_json` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'Observation JSON',
  `error_message` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL COMMENT 'Failure message',
  `created_at` datetime NOT NULL,
  `started_at` datetime NULL DEFAULT NULL,
  `finished_at` datetime NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `worker_run_id`(`worker_run_id` ASC) USING BTREE,
  INDEX `idx_agent_worker_run_log_task_node_id`(`task_node_id` ASC) USING BTREE,
  INDEX `idx_agent_worker_run_log_worker_type`(`worker_type` ASC) USING BTREE,
  INDEX `idx_agent_worker_run_log_status`(`status` ASC) USING BTREE,
  INDEX `idx_agent_worker_run_log_task_run_id`(`task_run_id` ASC) USING BTREE,
  INDEX `idx_agent_worker_run_log_created_at`(`created_at` ASC) USING BTREE,
  CONSTRAINT `agent_worker_run_log_ibfk_1` FOREIGN KEY (`task_run_id`) REFERENCES `agent_task_run` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `agent_worker_run_log_ibfk_2` FOREIGN KEY (`task_node_id`) REFERENCES `agent_task_node` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 574 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Table structure for ai_chat
-- ----------------------------
DROP TABLE IF EXISTS `ai_chat`;
CREATE TABLE `ai_chat`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '聊天记录ID',
  `user_id` int UNSIGNED NOT NULL COMMENT '用户ID',
  `message` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '用户消息',
  `response` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT 'AI回复',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `fk_ai_chat_user_idx`(`user_id` ASC) USING BTREE,
  INDEX `idx_created_at`(`created_at` DESC) USING BTREE,
  CONSTRAINT `fk_ai_chat_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = 'AI聊天记录表' ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Table structure for comment
-- ----------------------------
DROP TABLE IF EXISTS `comment`;
CREATE TABLE `comment`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '评论ID',
  `news_id` int UNSIGNED NOT NULL COMMENT '新闻ID',
  `user_id` int UNSIGNED NOT NULL COMMENT '用户ID',
  `parent_id` int UNSIGNED NULL DEFAULT NULL COMMENT '父评论ID',
  `root_id` int UNSIGNED NULL DEFAULT NULL COMMENT '根评论ID',
  `content` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '评论内容',
  `status` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'normal' COMMENT '评论状态',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `idx_comment_news_id`(`news_id` ASC) USING BTREE,
  INDEX `idx_comment_user_id`(`user_id` ASC) USING BTREE,
  INDEX `idx_comment_parent_id`(`parent_id` ASC) USING BTREE,
  INDEX `idx_comment_root_id`(`root_id` ASC) USING BTREE,
  INDEX `idx_comment_created_at`(`created_at` ASC) USING BTREE,
  CONSTRAINT `fk_comment_news_id` FOREIGN KEY (`news_id`) REFERENCES `news` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `fk_comment_user_id` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 31 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Table structure for favorite
-- ----------------------------
DROP TABLE IF EXISTS `favorite`;
CREATE TABLE `favorite`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '收藏ID',
  `user_id` int UNSIGNED NOT NULL COMMENT '用户ID',
  `news_id` int UNSIGNED NOT NULL COMMENT '新闻ID',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '收藏时间',
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `user_news_unique`(`user_id` ASC, `news_id` ASC) USING BTREE,
  INDEX `fk_favorite_user_idx`(`user_id` ASC) USING BTREE,
  INDEX `fk_favorite_news_idx`(`news_id` ASC) USING BTREE,
  CONSTRAINT `fk_favorite_news` FOREIGN KEY (`news_id`) REFERENCES `news` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_favorite_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE = InnoDB AUTO_INCREMENT = 22 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = '收藏表' ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Table structure for history
-- ----------------------------
DROP TABLE IF EXISTS `history`;
CREATE TABLE `history`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '历史ID',
  `user_id` int UNSIGNED NOT NULL COMMENT '用户ID',
  `news_id` int UNSIGNED NOT NULL COMMENT '新闻ID',
  `view_time` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '浏览时间',
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `fk_history_user_idx`(`user_id` ASC) USING BTREE,
  INDEX `fk_history_news_idx`(`news_id` ASC) USING BTREE,
  INDEX `idx_view_time`(`view_time` DESC) USING BTREE,
  CONSTRAINT `fk_history_news` FOREIGN KEY (`news_id`) REFERENCES `news` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_history_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE = InnoDB AUTO_INCREMENT = 46 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = '浏览历史表' ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Table structure for news
-- ----------------------------
DROP TABLE IF EXISTS `news`;
CREATE TABLE `news`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '新闻ID',
  `title` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '新闻标题',
  `description` varchar(500) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT '新闻简介',
  `content` text CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '新闻内容',
  `image` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT '封面图片URL',
  `author` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT '作者',
  `publisher_user_id` int UNSIGNED NULL DEFAULT NULL COMMENT '发布者用户ID',
  `category_id` int UNSIGNED NOT NULL COMMENT '分类ID',
  `views` int UNSIGNED NOT NULL DEFAULT 0 COMMENT '浏览量',
  `publish_time` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '发布时间',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` tinyint(1) NOT NULL DEFAULT 0 COMMENT '是否已删除',
  `deleted_at` datetime NULL DEFAULT NULL COMMENT '删除时间',
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `fk_news_category_idx`(`category_id` ASC) USING BTREE,
  INDEX `idx_publish_time`(`publish_time` DESC) USING BTREE,
  INDEX `idx_news_publisher_user_id`(`publisher_user_id` ASC) USING BTREE,
  INDEX `idx_news_is_deleted`(`is_deleted` ASC) USING BTREE,
  CONSTRAINT `fk_news_category` FOREIGN KEY (`category_id`) REFERENCES `news_category` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_news_publisher_user_id` FOREIGN KEY (`publisher_user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 498 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = '新闻表' ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Table structure for news_category
-- ----------------------------
DROP TABLE IF EXISTS `news_category`;
CREATE TABLE `news_category`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '分类ID',
  `name` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '分类名称',
  `sort_order` int NOT NULL DEFAULT 0 COMMENT '排序顺序',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `name_UNIQUE`(`name` ASC) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 9 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = '新闻分类表' ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Table structure for notification
-- ----------------------------
DROP TABLE IF EXISTS `notification`;
CREATE TABLE `notification`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '通知ID',
  `recipient_user_id` int UNSIGNED NOT NULL COMMENT '接收通知用户ID',
  `sender_user_id` int UNSIGNED NOT NULL COMMENT '发送通知用户ID',
  `type` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '通知类型',
  `biz_key` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `news_id` int UNSIGNED NOT NULL COMMENT '新闻ID',
  `comment_id` int UNSIGNED NULL DEFAULT NULL COMMENT '当前评论ID',
  `target_comment_id` int UNSIGNED NULL DEFAULT NULL COMMENT '被回复评论ID',
  `root_comment_id` int UNSIGNED NULL DEFAULT NULL COMMENT '根评论ID',
  `content` varchar(500) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '通知内容',
  `is_read` tinyint(1) NOT NULL DEFAULT 0 COMMENT '是否已读',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `uq_notification_recipient_type_biz_key`(`recipient_user_id` ASC, `type` ASC, `biz_key` ASC) USING BTREE,
  UNIQUE INDEX `uk_notification_recipient_type_comment`(`recipient_user_id` ASC, `type` ASC, `comment_id` ASC) USING BTREE,
  INDEX `idx_notification_recipient_user_id`(`recipient_user_id` ASC) USING BTREE,
  INDEX `idx_notification_sender_user_id`(`sender_user_id` ASC) USING BTREE,
  INDEX `idx_notification_news_id`(`news_id` ASC) USING BTREE,
  INDEX `idx_notification_comment_id`(`comment_id` ASC) USING BTREE,
  INDEX `idx_notification_is_read`(`is_read` ASC) USING BTREE,
  INDEX `idx_notification_created_at`(`created_at` ASC) USING BTREE,
  CONSTRAINT `fk_notification_comment_id` FOREIGN KEY (`comment_id`) REFERENCES `comment` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `fk_notification_news_id` FOREIGN KEY (`news_id`) REFERENCES `news` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `fk_notification_recipient_user_id` FOREIGN KEY (`recipient_user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `fk_notification_sender_user_id` FOREIGN KEY (`sender_user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 16 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Table structure for related_news
-- ----------------------------
DROP TABLE IF EXISTS `related_news`;
CREATE TABLE `related_news`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '关联ID',
  `news_id` int UNSIGNED NOT NULL COMMENT '新闻ID',
  `related_news_id` int UNSIGNED NOT NULL COMMENT '相关新闻ID',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `news_related_unique`(`news_id` ASC, `related_news_id` ASC) USING BTREE,
  INDEX `fk_related_news_news_idx`(`news_id` ASC) USING BTREE,
  INDEX `fk_related_news_related_idx`(`related_news_id` ASC) USING BTREE,
  CONSTRAINT `fk_related_news_news` FOREIGN KEY (`news_id`) REFERENCES `news` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_related_news_related` FOREIGN KEY (`related_news_id`) REFERENCES `news` (`id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = '相关新闻关联表' ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Table structure for search_history
-- ----------------------------
DROP TABLE IF EXISTS `search_history`;
CREATE TABLE `search_history`  (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '搜索历史ID',
  `user_id` int UNSIGNED NOT NULL COMMENT '用户ID',
  `keyword` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '搜索关键词',
  `search_count` int NOT NULL DEFAULT 1 COMMENT '搜索次数',
  `last_search_time` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '最后搜索时间',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `user_keyword_unique`(`user_id` ASC, `keyword` ASC) USING BTREE,
  INDEX `idx_search_history_user_id`(`user_id` ASC) USING BTREE,
  INDEX `idx_search_history_last_search_time`(`last_search_time` ASC) USING BTREE,
  CONSTRAINT `fk_search_history_user_id` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 12 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Table structure for user
-- ----------------------------
DROP TABLE IF EXISTS `user`;
CREATE TABLE `user`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '用户ID',
  `username` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '用户名',
  `password` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '密码（加密存储）',
  `nickname` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT '昵称',
  `avatar` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT '头像URL',
  `gender` enum('male','female','unknown') CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT 'unknown' COMMENT '性别',
  `bio` varchar(500) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT '个人简介',
  `phone` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT '手机号',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `username_UNIQUE`(`username` ASC) USING BTREE,
  UNIQUE INDEX `phone_UNIQUE`(`phone` ASC) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 19 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = '用户信息表' ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Table structure for user_token
-- ----------------------------
DROP TABLE IF EXISTS `user_token`;
CREATE TABLE `user_token`  (
  `id` int UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '令牌ID',
  `user_id` int UNSIGNED NOT NULL COMMENT '用户ID',
  `token` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '令牌值',
  `expires_at` timestamp NOT NULL COMMENT '过期时间',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `token_UNIQUE`(`token` ASC) USING BTREE,
  INDEX `fk_user_token_user_idx`(`user_id` ASC) USING BTREE,
  CONSTRAINT `fk_user_token_user` FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE = InnoDB AUTO_INCREMENT = 15 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = '用户令牌表' ROW_FORMAT = DYNAMIC;

SET FOREIGN_KEY_CHECKS = 1;
