### 5.3 이번 pull의 DB v1.15를 사용하는 방법

확인 기준은 `2d0bf31`의 **저장소 정의**다. 실행 중인 DB에 마이그레이션이 적용됐다는 뜻이 아니다. 이번 작업에서는 DB 조회·재적재·서비스 재시작을 하지 않았다.

| 소스 | 확인된 변경 | AI 설계에 반영 |
|---|---|---|
| `backend/db/migrations/0011_redundancy_group.sql` | 이중화 그룹·유형·required_run_count | 예비 관계를 이름의 A/B나 N 점수로 추정하지 않고 공식 관계로 조회 |
| `0013_equipment_tag_names.sql` | tag_name, location, measure_code 추가 | DB 필드 그대로 MCP/selected_tags에 전달. 별도 axis 칼럼을 요구하지 않음 |
| `seed/01_master.sql` | 설비 48대·태그 181개, C-2100/C-2110은 각 6태그 | 한 종류당 센서 하나라는 가정 폐기. 태그 ID 목록으로 선택 |
| `seed/02_timeseries.sql` | DE/NDE 진동, 커플링 진동, 정상 윤활·온도 시나리오 | 비교 대상의 위치·물리량·단위·시간을 함께 확인 |
| `0014_reload_seed.sql` | 기존 DB 재적재, T=2026-12-20 00:00, days=20 | 오래된 태그·사건·검색 캐시를 새 데이터로 오인하지 않도록 복원 검증 |
| `Tag.java`, `JdbcTagRepository.java`, `TagRowResponse.java` | 새 태그 메타데이터 아직 미노출 | DB 변경 없이 BE SELECT/모델/DTO/OpenAPI → AI 어댑터 연결 필요 |

0012 파일은 이 checkout에 없다. 번호가 비었다는 이유로 AI가 마이그레이션을 추가하거나 재번호하지 않는다. AGENTS.md의 과거 S 번호/도구 개수는 현재 코드 및 이번 v3 번호와 구분한다.

#### 카탈로그·태그·관계

- 계층은 Unit Group → Unit → 선택적 Train → Equipment. 권한은 인증된 사용자의 유닛 그룹에서 확정하며, equipment.unit_id를 기준으로 교집합을 적용한다. process_name은 이전 인터페이스 호환용이고 소속의 원본은 아니다.
- 설비의 `equip_category=회전기계|보조계통`을 보존한다. CPL/LOU/DGS/ASV를 기존 7종 설비 enum에 억지로 넣지 않는다. train membership은 동작 묶음이지 물리적 인접 방향을 증명하는 관계가 아니다.
- RG-01은 트레인 A/B 교체 단위다. 구성원 5개를 예비기 5대라고 세지 않고 다른 train_id 한 묶음으로 반환한다. 유형이 설비인 그룹은 다른 equip_id가 교체 단위다. required_run_count도 각각 트레인/설비 단위로 센다.
- 병렬 RC-2400A/B, P-2111A/B, F-2501A/B는 이름이 A/B여도 예비 관계가 아니다. 권한 밖 구성원이 있거나 데이터가 불완전하면 `availability=unknown, coverage=partial`로 반환한다.
- `tag_name/location/measure_code`는 nullable이다. 정보가 없으면 tag_id·공식 표시값으로 후보를 보여주고 필요한 위치를 묻는다. 명시한 DE/Y 조건을 확인 못했다고 아무 진동 센서나 고르지 않는다.

| 대상 | 실제 태그/측정 코드 | 단위·기준 |
|---|---|---|
| C-2100 DE X/Y | VI-C2100-DE-X / VI-C2100-DE-Y · SHAFT_VIBRATION | µm pk-pk · Soft High 65 / Trip High 90 |
| C-2100 NDE X/Y | VI-C2100-NDE-X / VI-C2100-NDE-Y · SHAFT_VIBRATION | µm pk-pk · 같은 한계값, 위치는 다름 |
| C-2100 DE 베어링 온도 | TI-C2100-DE-JB · BEARING_METAL_TEMP | °C · Soft High 80 / Trip High 100 |
| C-2100 회전수 | SI-C2100 · ROTATIONAL_SPEED | rpm · 하한/상한은 해당 태그 limits 사용 |
| CPL-2100 인접 진동 | VI-CPL2100-R · CASING_VIBRATION | mm/s RMS · Soft High 4.5 / Trip High 7.1 |
| LOU-2100 공급 온도/압력 | TI-LOU2100-SUP / PI-LOU2100-SUP | °C / bar · 윤활유 상태·금속 입자·공급량과 같은 측정이 아님 |

두 진동의 시간적 패턴은 함께 볼 수 있지만 µm pk-pk와 mm/s RMS의 크기·평균·차이를 직접 계산하지 않는다. 변위↔속도 환산은 주파수·파형 조건 없이 하지 않는다. 같은 온도 분류라도 베어링 금속/윤활유/권선 온도를 구분한다. 이 구분을 RAG 조건 비교에도 적용한다.

#### 알람과 시각

DB 알람 한 행은 설비의 30분 집계창이다. 기본 표시 목록은 backend 순위대로 **설비별 한 항목**이다. unit/train은 검색 범위이며 기본 `COALESCE(train_id,equip_id)` 그룹화는 사용하지 않는다. C-2100/CPL-2100은 같은 트레인이어도 각각 선택할 수 있다. 점수 합산이나 새로운 위험 등급을 만들지 않는다. 미해결 집계창 수, 해당 설비 수, 표시한 설비 수를 각각 반환한다. 기본 표시 5개, 명시 N 우선이며 다음 페이지도 같은 필터·정렬 snapshot에서 중복 없이 이어간다.

v1.15 seed 설명에서 현재 이상은 C-2100 152점, CPL-2100 144점, RC-2400A 121점, P-2201A 112점, F-2501A 36점이다. C-2100/CPL-2100은 같은 트레인이지만 기본 설비 목록에서는 두 항목이다. T-2100 온도 이상은 과거다. 과거의 미처리 창도 있으므로 **현재 이상 5대와 전체 미해결 설비 6대는 다른 집계**다. 조회 기간·resolved 조건을 명시하고 실제 API 결과로 계산한다. README 숫자를 답변에 하드코딩하지 않는다.

기존 DB에 0014가 적용되면 1분 원시값 범위는 2026-11-30 00:00부터 2026-12-19 23:59까지다. 메인 상황은 T−100분인 12/19 22:20부터다. 빈 DB에서 0014는 건너뛰며 `load.sh` 기본 실행은 실행 시각/14일을 쓰므로 반드시 같지는 않다. 단순 pull은 DB를 바꾸지 않는다. 0014를 실행하면 사용자 계정·비밀번호는 보존하지만 대화·보고서·체크리스트와 데모 측정값은 재적재된다.

AI의 조회 anchor는 BE의 dataTime 규칙과 일치시킨다: 마지막 poll SUCCESS면 end, RUNNING/FAILED면 start, 이력이 없으면 now. 태그 하나의 최신 시각이나 오래된 AI 상수를 시스템 시각으로 쓰지 않는다. wall_clock_at과 snapshot_at을 둘 다 보존하고 데모 기준시각의 관측을 실제 현재 상태라고 단정하지 않는다. timestamp는 한국 시간으로 해석 후 offset을 명시한다.

7일 평소 비교는 `[snapshot_at-7일, snapshot_at)` 원시 유효값 sum/count로 계산한다. 집계 평균들의 단순 평균을 쓰지 않는다. 기존 집계 테이블에 count/sum이 없으므로 BE read-only 통계 응답을 추가하는 것이 우선이며 새 DB 칼럼은 필수가 아니다. 요청 기간, 진행 상태 확인 기간, 고정 7일 비교 기간을 따로 유지한다.

#### 수치·원인 검증의 경계

1. 관측의 subject/tag/measure_code/unit/time을 확인한 뒤에만 문서 조건과 대조한다. 스펙트럼 2X, 순간 스파이크, 지속 상승은 현재 RMS/변위 한 값만으로 판정하지 않는다. 미측정은 unknown이다.
2. 숫자는 도구 사실에 참조를 붙여 표시하고 코드가 단위·차이·비율을 계산한다. 분모 0, NULL, 표본 부족은 계산 보류. 문장에 숫자가 있다는 이유만으로 설명 전체를 버리지 않는다.
3. 초기 품질 설정 제안은 7일 평균 유효표본 90% 이상·최대 연속 공백 1시간 이하, 짧은 추이 최소 3시점이다. 이는 분석 표시 기준이며 안전 기준이 아니다. 기준 미달에도 실제 관측값은 남기고 비교·추세 주장만 제한한다. 현장 기준과 검증 데이터로 조정한다.
4. 진행 방향은 비교 가능한 시계열에서 코드가 구한다. 끝값 증가와 지속 증가를 구분하고, 불규칙 간격·누락·상수열에서는 선후관계를 단정하지 않는다. 신선도 기준은 측정 주기에 근거한 설정으로 두며 태그별 근거가 없으면 준비 완료를 선언하지 않는다.
5. 후보는 독립된 조건별 support/contradict/unknown과 출처를 보존한다. 같은 문장을 여러 청크에서 찾았다고 표를 더 주지 않는다. LLM이 증상 적합도와 모순을 설명하며, 코드는 실제 근거/관측 연결·모순 누락·순위 중복을 검사한다. 과거 CONFIRMED를 현재 적합도보다 우선하지 않는다. 명확한 우열이 없으면 공동 우선/추가 확인으로 제시한다.

#### 사건·체크리스트 저장

`app.action_checklist`는 session당 한 행이고, 현재 API가 items를 text/done/doc로 재구성한다. 따라서 JSONB에 키를 더 넣는 것만으로는 충분하지 않다.

1. AI 영속 저장소에 case별 원본 목록·이력·revision과 pending write receipt를 저장한다. 현재 `/state=emptyDir`이므로 인프라가 PVC를 붙이기 전에는 재배포 복원을 보장할 수 없다. 1 replica/단일 writer를 유지하고 세션별 요청을 직렬화한다.
2. DB의 한 행은 활성 case의 표시본이다. API envelope/각 item에 case_id·checklist_id·revision·item_id와 metadata를 보존한다. ETag는 행 전체의 결정적인 직렬화 해시로 계산한다.
3. case 전환 전 현재 표시본의 사용자 체크를 binding 검증 후 원본에 병합한다. 그 다음 새 사건 표시본을 조건부 교체한다. 오래된 브라우저의 다른 사건 patch는 거부하고 새 표시본을 요청한다.
4. DB와 AI SQLite 사이 분산 트랜잭션은 없으므로 pending write → BE 조건부 저장 → receipt 확정 순서를 기록한다. 장애 후 동일 idempotency key로 receipt/표시본을 대조한다. 성공했던 저장을 새 목록으로 다시 만들지 않는다.
5. 사용자 체크는 수행 보고로 보존하지만 센서 검증을 자동 통과시키지 않는다. 정정은 해당 observation/proof를 inactive로 하고 영향받은 verification을 다시 평가한다. 사건·항목 전체를 지우지 않는다.
6. DB 재적재 뒤에는 소유 세션의 생성 시각/메시지 anchor와 카탈로그 버전을 확인한다. 같은 seeded session ID가 재등장해도 이전 AI 사건을 붙이지 않는다. 삭제/교체 태그와 RAG 색인 버전이 다른 캐시는 재검증한다. 관계 DB만 바뀌었다고 외부 문서 인덱스가 갱신됐다고 가정하지 않는다.

BE 작업 후보는 `master/{Equipment,Tag,JdbcEquipmentRepository,JdbcTagRepository}.java`, equipment DTO, 센서 통계 endpoint, checklist DTO/서비스·OpenAPI다. FE는 selection/chart/grouped checklist 연결만 필요하다. 이번 산출물은 이 변경의 계약을 적은 것이며 실제 파일은 수정하지 않았다.
