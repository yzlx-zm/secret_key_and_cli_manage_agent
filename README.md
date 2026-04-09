# DevKey Manager - LLM驱动的开发密钥管理器

管理嵌入式/Linux驱动开发中的环境变量、账号密码、API密钥等敏感信息。

## 功能

- **自然语言交互**：通过自然语言存储和查询信息
- **加密存储**：AES (Fernet) 加密，主密码保护
- **多模型支持**：OpenAI / Claude / Ollama 可切换
- **智能意图识别**：LLM 自动识别存储/查询/更新/删除操作
- **剪贴板集成**：查询结果自动复制，30秒后清除
- **密码生成器**：生成随机强密码
- **备份恢复**：一键备份，支持恢复
- **导入导出**：JSON/YAML 格式
- **审计日志**：记录所有操作

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 启动

```bash
python run.py
```

首次运行会进入设置向导，创建主密码并配置 LLM 提供者。

### 命令行参数

```bash
python run.py                  # 启动交互模式
python run.py --setup          # 重新运行设置向导
python run.py --provider ollama  # 指定 LLM 提供者
python run.py --data-dir ./my-data  # 指定数据目录
```

## 使用示例

```
devkey> 帮我存储 smart-lock 项目的环境变量：export DB_HOST=192.168.1.100，export DB_PORT=3306

devkey> smart-lock 后台的账号密码是什么？

devkey> 列出所有项目

devkey> 帮我生成一个16位密码
```

## 斜杠命令

| 命令 | 说明 |
|------|------|
| `/help` | 显示帮助 |
| `/list [项目]` | 列出条目 |
| `/search 关键词` | 搜索条目 |
| `/config` | 查看配置 |
| `/provider` | 查看/切换 LLM |
| `/lock` | 锁定会话 |
| `/unlock` | 解锁会话 |
| `/backup` | 创建备份 |
| `/export [路径]` | 导出数据 |
| `/password [长度]` | 生成密码 |
| `/quit` | 退出 |

## 打包为 EXE

```bash
pip install pyinstaller
pyinstaller build/devkey_manager.spec --clean
# 输出: dist/DevKeyManager.exe
```

## 数据安全

- 所有敏感数据使用 Fernet (AES-128-CBC + HMAC-SHA256) 加密
- 密钥通过 PBKDF2-HMAC-SHA256 从主密码派生（600,000次迭代）
- 主密码仅在内存中缓存，15分钟无操作自动锁定
- 剪贴板内容30秒后自动清除

## 项目结构

```
devkey_manager/
├── cli/          # CLI 交互层
├── agent/        # LLM 智能层（意图识别）
├── llm/          # 多模型 LLM 客户端
├── store/        # 数据持久化层
├── crypto/       # 加密层
├── config/       # 配置管理
└── utils/        # 工具模块
```
