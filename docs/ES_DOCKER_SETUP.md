# Elasticsearch Docker 启动教程

## 概述

本教程介绍如何使用Docker快速搭建Elasticsearch环境，用于招股说明书文档的索引和搜索。

## 前置要求

- Docker 和 Docker Compose 已安装
- 至少 4GB 可用内存
- 至少 10GB 可用磁盘空间

## 快速启动

### 1. 启动ES服务

```bash
# 在项目根目录下运行
docker-compose up -d
```

### 2. 检查服务状态

```bash
# 检查容器状态
docker-compose ps

# 检查ES健康状态
curl -X GET "localhost:9200/_cluster/health?pretty"
```

### 3. 访问Kibana（可选）

打开浏览器访问：http://localhost:5601

## 详细配置

### Docker Compose 配置说明

```yaml
version: '3.8'

services:
  elasticsearch:
    image: elasticsearch:8.11.0
    container_name: financial_es
    environment:
      - discovery.type=single-node          # 单节点模式
      - xpack.security.enabled=false       # 禁用安全功能
      - "ES_JAVA_OPTS=-Xms512m -Xmx512m"  # JVM内存设置
      - cluster.name=financial-cluster     # 集群名称
      - node.name=financial-node           # 节点名称
    ports:
      - "9200:9200"  # ES HTTP端口
      - "9300:9300"  # ES 传输端口
    volumes:
      - es_data:/usr/share/elasticsearch/data    # 数据持久化
      - es_logs:/usr/share/elasticsearch/logs    # 日志持久化
    networks:
      - financial_network
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "curl -f http://localhost:9200/_cluster/health || exit 1"]
      interval: 30s
      timeout: 10s
      retries: 5

  kibana:
    image: kibana:8.11.0
    container_name: financial_kibana
    environment:
      - ELASTICSEARCH_HOSTS=http://elasticsearch:9200
    ports:
      - "5601:5601"  # Kibana端口
    networks:
      - financial_network
    depends_on:
      - elasticsearch
    restart: unless-stopped

volumes:
  es_data:
    driver: local
  es_logs:
    driver: local

networks:
  financial_network:
    driver: bridge
```

### 环境变量说明

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| discovery.type | 集群发现类型 | single-node |
| xpack.security.enabled | 是否启用安全功能 | false |
| ES_JAVA_OPTS | JVM内存设置 | -Xms512m -Xmx512m |
| cluster.name | 集群名称 | financial-cluster |
| node.name | 节点名称 | financial-node |

## 常用操作

### 启动服务

```bash
# 后台启动
docker-compose up -d

# 前台启动（查看日志）
docker-compose up
```

### 停止服务

```bash
# 停止服务
docker-compose down

# 停止并删除数据卷
docker-compose down -v
```

### 查看日志

```bash
# 查看ES日志
docker-compose logs elasticsearch

# 查看Kibana日志
docker-compose logs kibana

# 实时查看日志
docker-compose logs -f elasticsearch
```

### 重启服务

```bash
# 重启所有服务
docker-compose restart

# 重启特定服务
docker-compose restart elasticsearch
```

## 性能调优

### 内存设置

根据服务器内存调整JVM设置：

```yaml
environment:
  - "ES_JAVA_OPTS=-Xms2g -Xmx2g"  # 2GB内存
```

### 系统设置

在Linux系统上，可能需要调整系统设置：

```bash
# 增加虚拟内存
sudo sysctl -w vm.max_map_count=262144

# 永久设置
echo "vm.max_map_count=262144" | sudo tee -a /etc/sysctl.conf
sudo sysctl -p
```

## 故障排除

### 1. 服务启动失败

```bash
# 检查容器状态
docker-compose ps

# 查看详细日志
docker-compose logs elasticsearch

# 检查端口占用
netstat -tulpn | grep 9200
```

### 2. 内存不足

```bash
# 检查系统内存
free -h

# 调整ES内存设置
# 修改 docker-compose.yml 中的 ES_JAVA_OPTS
```

### 3. 磁盘空间不足

```bash
# 检查磁盘空间
df -h

# 清理Docker数据
docker system prune -a
```

### 4. 网络连接问题

```bash
# 检查网络
docker network ls

# 检查容器网络
docker inspect financial_es
```

## 数据备份和恢复

### 备份数据

```bash
# 备份ES数据
docker run --rm -v financial_es_data:/data -v $(pwd):/backup alpine tar czf /backup/es_backup.tar.gz -C /data .
```

### 恢复数据

```bash
# 恢复ES数据
docker run --rm -v financial_es_data:/data -v $(pwd):/backup alpine tar xzf /backup/es_backup.tar.gz -C /data
```

## 监控和维护

### 健康检查

```bash
# 检查集群健康状态
curl -X GET "localhost:9200/_cluster/health?pretty"

# 检查索引状态
curl -X GET "localhost:9200/_cat/indices?v"
```

### 性能监控

```bash
# 查看节点统计
curl -X GET "localhost:9200/_nodes/stats?pretty"

# 查看索引统计
curl -X GET "localhost:9200/financial_documents/_stats?pretty"
```

## 安全配置

### 启用安全功能

```yaml
environment:
  - xpack.security.enabled=true
  - ELASTIC_PASSWORD=your_password
```

### 配置SSL/TLS

```yaml
environment:
  - xpack.security.http.ssl.enabled=true
  - xpack.security.http.ssl.key=/usr/share/elasticsearch/config/cert.key
  - xpack.security.http.ssl.certificate=/usr/share/elasticsearch/config/cert.crt
```

## 生产环境建议

1. **使用专用服务器**：避免与其他服务共享资源
2. **配置监控**：使用ELK Stack进行监控
3. **定期备份**：设置自动备份策略
4. **安全加固**：启用安全功能和SSL
5. **性能优化**：根据实际负载调整配置

## 常见问题

### Q: ES启动很慢怎么办？
A: 检查内存设置和系统资源，确保有足够的内存和CPU

### Q: 如何修改ES配置？
A: 可以通过环境变量或挂载配置文件的方式修改

### Q: 数据丢失了怎么办？
A: 定期备份数据，可以使用快照功能

### Q: 如何升级ES版本？
A: 修改docker-compose.yml中的镜像版本，然后重新部署

## 联系支持

如果遇到问题，请检查：
1. Docker和Docker Compose版本
2. 系统资源使用情况
3. 网络连接状态
4. 日志信息

更多信息请参考：[Elasticsearch官方文档](https://www.elastic.co/guide/index.html) 