# JRF to OZR Converter - Docker 배포 가이드

## 🐳 Docker로 실행하기

### 1. 사전 요구사항
- Docker 설치 (https://www.docker.com/get-started)
- Docker Compose 설치 (Docker Desktop에 포함)

### 2. 빠른 시작

#### Docker Compose 사용 (권장)
```bash
# 이미지 빌드 및 컨테이너 실행
docker-compose up -d

# 로그 확인
docker-compose logs -f

# 중지
docker-compose down
```

#### Docker 직접 사용
```bash
# 이미지 빌드
docker build -t jrf-converter .

# 컨테이너 실행
docker run -d \
  --name jrf-converter \
  -p 8000:8000 \
  -v $(pwd)/web/uploads:/app/web/uploads \
  -v $(pwd)/web/outputs:/app/web/outputs \
  jrf-converter

# 로그 확인
docker logs -f jrf-converter

# 중지 및 삭제
docker stop jrf-converter
docker rm jrf-converter
```

### 3. 접속
브라우저에서 http://localhost:8000 접속

### 4. 주요 명령어

```bash
# 컨테이너 상태 확인
docker-compose ps

# 실시간 로그 보기
docker-compose logs -f web

# 컨테이너 재시작
docker-compose restart

# 컨테이너 중지
docker-compose stop

# 컨테이너 중지 및 삭제
docker-compose down

# 이미지까지 삭제
docker-compose down --rmi all

# 볼륨까지 삭제 (업로드/출력 파일 모두 삭제됨)
docker-compose down -v
```

### 5. 환경 설정

#### 포트 변경
`docker-compose.yml` 파일에서 포트 수정:
```yaml
ports:
  - "9000:8000"  # 호스트:컨테이너
```

#### 워커 수 조정
`Dockerfile`의 CMD 수정:
```dockerfile
CMD ["uvicorn", "web.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

### 6. 프로덕션 배포

#### Nginx 리버스 프록시 설정 예시
```nginx
server {
    listen 80;
    server_name your-domain.com;

    client_max_body_size 100M;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

#### HTTPS 설정 (Let's Encrypt)
```bash
# Certbot 설치
sudo apt-get install certbot python3-certbot-nginx

# SSL 인증서 발급
sudo certbot --nginx -d your-domain.com
```

### 7. 모니터링

#### 헬스체크
```bash
curl http://localhost:8000
```

#### 리소스 사용량 확인
```bash
docker stats jrf-converter
```

#### 컨테이너 내부 접속
```bash
docker exec -it jrf-converter bash
```

### 8. 백업

#### 업로드/출력 파일 백업
```bash
# 백업
tar -czf backup_$(date +%Y%m%d).tar.gz web/uploads web/outputs

# 복원
tar -xzf backup_20240101.tar.gz
```

### 9. 문제 해결

#### 포트 충돌
```bash
# 사용 중인 포트 확인
netstat -ano | findstr :8000  # Windows
lsof -i :8000                 # Linux/Mac

# docker-compose.yml에서 다른 포트로 변경
```

#### 컨테이너가 시작되지 않음
```bash
# 로그 확인
docker-compose logs web

# 컨테이너 재빌드
docker-compose up -d --build
```

#### 파일 업로드 실패
```bash
# 볼륨 권한 확인
docker exec jrf-converter ls -la /app/web/uploads

# 권한 수정
docker exec jrf-converter chmod 777 /app/web/uploads
docker exec jrf-converter chmod 777 /app/web/outputs
```

### 10. 성능 최적화

#### 멀티 스테이지 빌드 (이미지 크기 최적화)
현재 Dockerfile은 이미 최적화되어 있습니다.

#### 캐시 활용
```bash
# 캐시 사용하여 빌드
docker-compose build

# 캐시 무시하고 빌드
docker-compose build --no-cache
```

### 11. Docker Hub에 배포

```bash
# 로그인
docker login

# 태그 지정
docker tag jrf-converter your-username/jrf-converter:latest
docker tag jrf-converter your-username/jrf-converter:v1.0

# 푸시
docker push your-username/jrf-converter:latest
docker push your-username/jrf-converter:v1.0

# 다른 서버에서 사용
docker pull your-username/jrf-converter:latest
docker run -d -p 8000:8000 your-username/jrf-converter:latest
```

### 12. 보안 권장사항

1. **환경 변수로 민감 정보 관리**
   ```yaml
   environment:
     - SECRET_KEY=${SECRET_KEY}
   ```

2. **읽기 전용 파일시스템**
   ```yaml
   read_only: true
   tmpfs:
     - /tmp
   ```

3. **리소스 제한**
   ```yaml
   deploy:
     resources:
       limits:
         cpus: '2'
         memory: 2G
       reservations:
         cpus: '1'
         memory: 1G
   ```

### 13. 로그 관리

```bash
# 로그 크기 제한 (docker-compose.yml에 이미 설정됨)
logging:
  driver: "json-file"
  options:
    max-size: "10m"
    max-file: "3"

# 로그 확인
docker-compose logs --tail=100 web

# 로그 파일 위치
/var/lib/docker/containers/<container-id>/<container-id>-json.log
```

## 📊 시스템 요구사항

- **최소**: CPU 1코어, RAM 512MB, 디스크 1GB
- **권장**: CPU 2코어, RAM 2GB, 디스크 5GB

## 🔧 개발 모드

코드 변경 시 자동 반영:
```yaml
# docker-compose.yml에 추가
volumes:
  - .:/app
command: uvicorn web.app:app --host 0.0.0.0 --port 8000 --reload
```

## 📝 라이선스

내부 사용을 위한 도구입니다.
