"""Generate ``skills.jsonl`` (the shipped skills gazetteer) from the compact table below.

``skills.jsonl`` is the source of truth that ships; this script exists so the
table stays reviewable. Re-run after editing::

    .venv/Scripts/python data/build_skills.py

Line format (one skill per line, inside a ``# category`` section)::

    Name | alias | alias          case-insensitive skill (spaCy LOWER patterns)
    !Name | alias | ~alias        case-sensitive skill (spaCy ORTH patterns)

For case-sensitive skills an alias prefixed with ``~`` expands to its common
case variants (as written, lower, UPPER, Capitalised, Title Case), so e.g.
``!TypeScript | ~TypeScript | TS`` matches "typescript" and "TYPESCRIPT" but
only the exact capitalised "TS". Use ``!`` for anything whose lowercase form is
an ordinary English word ("go", "excel", "spark", "rust", "swift", "react").
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "skills.jsonl"

TABLE = r"""
# language
Python | Python3 | Python 3 | Python 2 | Python 2.7
Java | Java 8 | Java 11 | Java 17 | Java 21 | Core Java | Java SE
JavaScript | JS | ES6 | ES5 | ES2015 | ES2017 | ECMAScript | Vanilla JS | Vanilla JavaScript | Javascript ES6
!TypeScript | ~TypeScript | TS
!Go | ~Golang | ~Go lang | ~Go language | ~Go programming
C++ | cpp | C plus plus | C++11 | C++14 | C++17 | C++20 | Modern C++
C# | C sharp | CSharp | C#.NET
!C | ANSI C | ~C99 | ~C11 | ~C programming | ~C language
SQL | Structured Query Language | SQL queries
!R | ~R programming | ~R language | ~R Studio | ~RStudio | ~Rlang
!Ruby | ~Ruby programming | ~Ruby language
!Rust | ~Rustlang | ~Rust lang | ~Rust programming
!Swift | ~Swift 5 | ~Swift programming | ~Swift language
Kotlin
Scala
PHP | PHP 7 | PHP 8
Perl
Lua
Haskell
Erlang
!Elixir | ~Elixir lang
Clojure | ClojureScript
F# | FSharp | F sharp
OCaml
Objective-C | ObjC | Obj-C | Objective C
!Dart | ~Dart lang | ~Dart programming
!Julia | ~Julia lang | ~JuliaLang | ~Julia programming
MATLAB | Matlab programming
!SAS | ~SAS programming | ~SAS Base | ~Base SAS | ~SAS Enterprise Guide
!Groovy | ~Apache Groovy
Visual Basic | VB6 | Visual Basic 6
VBA | Visual Basic for Applications | Excel VBA
VB.NET | Visual Basic .NET
Fortran
COBOL
Assembly Language | x86 Assembly | ARM Assembly | Assembly programming | MIPS Assembly
!Bash | ~Bash scripting | ~Bash script | ~Bash scripts | ~BASH
Shell Scripting | Shell scripts | Shell script | Unix shell scripting | Linux shell scripting | Unix Shell | Shell programming
PowerShell | Powershell scripting
Solidity
Prolog
Lisp | Common Lisp
Zig
!Apex | ~Salesforce Apex | ~Apex programming
ABAP | SAP ABAP
PL/SQL | PLSQL
T-SQL | TSQL | Transact-SQL
HTML | HTML5 | HTML 5 | XHTML
CSS | CSS3 | CSS 3 | Cascading Style Sheets
Sass | SCSS
WebAssembly | Wasm
CUDA
OpenCL
Verilog
VHDL
SystemVerilog
VBScript
CoffeeScript
GraphQL | Graph QL
!Elm | ~Elm lang | ~Elm language
Smalltalk
Delphi | Object Pascal

# frontend
!React | ~React.js | ~ReactJS | ~React JS | REACT | ~React 18 | ~React Hooks
React Native | ReactNative | React-Native
Next.js | NextJS | Next JS | Next.js 13 | Next.js 14 | Nextjs
Vue.js | Vue | VueJS | Vue 3 | Vue.js 3 | Vue 2 | Vuejs
Vuex
Pinia
Nuxt.js | Nuxt | NuxtJS | Nuxt 3
!Angular | ~Angular 2 | ANGULAR | ~Angular2 | ~Angular 2+ | ~Angular framework
AngularJS | Angular.js | Angular JS | Angular 1
Svelte
SvelteKit | Svelte Kit
Ember.js | EmberJS | Ember JS
Backbone.js | BackboneJS
jQuery | JQuery UI
Redux | Redux Toolkit | Redux-Saga | Redux Saga
MobX
Zustand
RxJS
!Tailwind CSS | ~Tailwind CSS | ~TailwindCSS | Tailwind | TAILWIND
!Bootstrap | ~Twitter Bootstrap | ~Bootstrap 4 | ~Bootstrap 5 | BOOTSTRAP
Material UI | MUI | Material-UI | MaterialUI
Chakra UI
Ant Design | AntD
shadcn/ui | shadcn | shadcn ui
Styled Components | styled-components
Webpack
Vite | Vite.js | ViteJS
Babel | Babel.js
!Rollup | ~Rollup.js | ~RollupJS
esbuild
!Gulp | ~Gulp.js | ~GulpJS
Three.js | ThreeJS
D3.js | D3 | D3js
WebGL
!Storybook | ~Storybook.js | STORYBOOK
!Gatsby | ~Gatsby.js | ~GatsbyJS
!Remix | ~Remix.run | ~Remix framework
!Astro | ~Astro.build | ~Astro framework
Preact
SolidJS | Solid.js
Alpine.js | AlpineJS
htmx | HTMX
Web Components
Progressive Web Apps | PWA | PWAs | Progressive Web App
Responsive Design | Responsive Web Design
Web Accessibility | WCAG | a11y | WCAG 2.1 | ADA compliance | Section 508
Single Page Applications | Single-Page Applications | Single Page Application
!Electron | ~Electron.js | ~ElectronJS
Frontend Development | Front-End Development | Front End Development | Frontend Engineering | Front-end Engineering
Web Development | Web Dev | Web Application Development
Full-Stack Development | Full Stack Development | Fullstack Development | Full-Stack Engineering | Full Stack Engineering
Browser DevTools | Chrome DevTools
Web Performance | Core Web Vitals | Web Performance Optimization
Micro Frontends | Micro-frontends | Microfrontends
Server-Side Rendering | SSR | Server Side Rendering
JSON
XML
AJAX
DOM Manipulation | DOM manipulation techniques
!Handlebars | ~Handlebars.js | ~HandlebarsJS
Jinja | Jinja2
!Pug | ~Pug.js
!Leaflet | ~Leaflet.js | ~LeafletJS
Mapbox
Chart.js | ChartJS
Highcharts
ECharts | Apache ECharts

# mobile
Android | Android Development | Android SDK | Android App Development
iOS | iOS Development | iOS App Development | iOS SDK
!Flutter | ~Flutter SDK | FLUTTER
SwiftUI | Swift UI
UIKit
Jetpack Compose
Xamarin | Xamarin.Forms
!Ionic | ~Ionic Framework
Cordova | Apache Cordova | PhoneGap
!Expo | ~Expo Go | ~Expo SDK
Kotlin Multiplatform | KMP | Kotlin Multiplatform Mobile
Mobile Development | Mobile App Development | Mobile Application Development | Mobile Apps Development
Core Data
Firebase Cloud Messaging | FCM
App Store Optimization | ASO
Room Database | Android Room
!Retrofit | ~Retrofit2
Cocoa Touch
Combine framework
RxSwift
RxJava
Android Jetpack

# backend
!Node.js | ~Node.js | ~NodeJS | ~Node JS | Node | ~Node.js 18
!Express.js | ~Express.js | ~ExpressJS | ~Express JS | Express
NestJS | Nest.js | Nest JS
Fastify
Koa | Koa.js
Hapi.js
Django | Django framework
Django REST Framework | DRF | Django Rest | Django REST
FastAPI | Fast API
!Flask | ~Flask framework | FLASK | ~Flask API
Spring Boot | SpringBoot | Spring-Boot | Spring Boot 3
Spring Framework | Spring MVC | Spring Core | Spring framework
Spring Cloud
Spring Security
Spring Data | Spring Data JPA
Hibernate | Hibernate ORM
JPA | Java Persistence API
Java EE | J2EE | Jakarta EE | JEE
!Maven | ~Apache Maven | MAVEN
Gradle
!Ruby on Rails | ~Ruby on Rails | RoR | Rails | ~Rails 7 | ~Ruby-on-Rails
Sinatra framework
Laravel
Symfony
CodeIgniter
CakePHP
Phoenix Framework | Elixir Phoenix
ASP.NET | ASP.NET Core | ASP.NET MVC | ASP.NET Web API | ASP .NET
.NET | .NET Core | .NET Framework | dotnet | DotNet | .NET 6 | .NET 7 | .NET 8
Entity Framework | EF Core | Entity Framework Core
Blazor
LINQ
WCF | Windows Communication Foundation
WPF | Windows Presentation Foundation
WinForms | Windows Forms
!Gin | ~Gin Gonic | ~Gin-Gonic | ~Gin framework
Actix | Actix Web | Actix-web
Tokio
Ktor
Micronaut
Quarkus
Vert.x
Play Framework
Akka
gRPC | GRPC
Protocol Buffers | Protobuf | protobufs
!REST APIs | ~REST APIs | ~REST API | ~RESTful APIs | ~RESTful API | ~RESTful | REST | ~RESTful services | ~RESTful web services | ~REST services | ~RESTful Web APIs | ~REST endpoints
!SOAP | ~SOAP APIs | ~SOAP web services | ~SOAP services
WebSockets | WebSocket | Web Sockets
Socket.IO | SocketIO | Socket.io
Microservices | Microservice architecture | Micro-services | Microservices architecture | Microservice
Event-Driven Architecture | Event Driven Architecture | Event-driven systems
Serverless | Serverless Architecture | Serverless Computing
API Design | API Development | API development
!OpenAPI | ~OpenAPI | Swagger | SWAGGER | ~OpenAPI Specification | ~Swagger UI | ~OpenAPI 3
Apollo GraphQL | Apollo Server | Apollo Client
Prisma | Prisma ORM
Sequelize
TypeORM
SQLAlchemy
Mongoose
Drizzle ORM
Celery
RabbitMQ | Rabbit MQ
Kafka | Apache Kafka | Kafka Streams | Confluent Kafka
ActiveMQ | Apache ActiveMQ
NATS
ZeroMQ | ZMQ
Message Queues | Message Queue | Message Brokers | Message Queuing
Nginx | NGINX
Apache HTTP Server | Apache httpd | Apache Web Server
Tomcat | Apache Tomcat
Gunicorn
Uvicorn
Pydantic
OAuth | OAuth 2.0 | OAuth2 | OAuth 2
JWT | JSON Web Tokens | JSON Web Token
OpenID Connect | OIDC
SAML | SAML 2.0
Keycloak
Auth0
Firebase | Google Firebase | Firebase Auth | Firebase Authentication
Supabase
Strapi
Contentful
Sanity CMS | Sanity.io
WordPress | Wordpress development
Shopify | Shopify Liquid
Magento
Drupal
Joomla
!Stripe | ~Stripe API | ~Stripe Payments
Twilio
SendGrid
Elastic Beanstalk | AWS Elastic Beanstalk
Backend Development | Back-End Development | Back End Development | Backend Engineering | Back-end Engineering
Web Services | Web Service
Caching | Cache Optimization
Inngest
!Temporal | ~Temporal.io | ~Temporal workflows
tRPC
Deno
!Bun | ~Bun.js | ~Bun runtime
Kong | Kong Gateway
Webhooks | Webhook

# database
PostgreSQL | Postgres | psql | postgresql | PostgresSQL | Postgre SQL | Postgres SQL
PostGIS
MySQL | My SQL
MariaDB
SQLite | SQLite3
Microsoft SQL Server | SQL Server | MSSQL | MS SQL | MS SQL Server | MS-SQL
Oracle Database | Oracle DB | Oracle RDBMS | Oracle 11g | Oracle 12c | Oracle 19c | Oracle SQL
MongoDB | Mongo | Mongo DB | MongoDB Atlas
Redis | Redis Cache | ElastiCache
!Cassandra | ~Apache Cassandra | CASSANDRA
DynamoDB | Amazon DynamoDB | AWS DynamoDB | Dynamo DB
Couchbase
CouchDB | Apache CouchDB
Neo4j | Cypher query language
Elasticsearch | Elastic Search | ElasticSearch
OpenSearch | Amazon OpenSearch
Solr | Apache Solr
Firestore | Cloud Firestore | Google Firestore
!Snowflake | ~Snowflake Data Cloud | SNOWFLAKE | ~SnowSQL
BigQuery | Google BigQuery | Big Query | GCP BigQuery
Redshift | Amazon Redshift | AWS Redshift
ClickHouse
CockroachDB
TimescaleDB
InfluxDB
Memcached
HBase | Apache HBase
Teradata
IBM Db2 | DB2 | Db2
!Pinecone | ~Pinecone DB | ~Pinecone vector database
Weaviate
Milvus
Qdrant
pgvector | pg_vector
ChromaDB | Chroma DB
FAISS | Faiss
Vector Databases | Vector Database | Vector DB | Vector DBs | Vector Stores | Vector Store
NoSQL | No-SQL
Database Design | Database Schema Design | Schema Design
Database Administration | DBA | Database Management
Stored Procedures | Stored Procedure
Query Optimization | SQL Optimization | Query Tuning | SQL Tuning | SQL Performance Tuning
Microsoft Access | MS Access
Azure Cosmos DB | Cosmos DB | CosmosDB
Amazon Aurora | AWS Aurora | Aurora PostgreSQL | Aurora MySQL
Amazon RDS | AWS RDS | RDS
!Hive | ~Apache Hive | ~HiveQL | HIVE
Presto | PrestoDB
Trino
!Druid | ~Apache Druid
Delta Lake
!Iceberg | ~Apache Iceberg
Apache Hudi | Hudi
ArangoDB
Realm Database | MongoDB Realm
SSIS | SQL Server Integration Services
SSRS | SQL Server Reporting Services
SSAS | SQL Server Analysis Services
Sybase
Amazon Neptune | AWS Neptune
SurrealDB
DuckDB
Database Migrations | Schema Migrations
ORM | Object-Relational Mapping | Object Relational Mapping
Data Replication | Database Replication
Sharding | Database Sharding

# cloud
AWS | Amazon Web Services | Amazon AWS | AWS Cloud
GCP | Google Cloud | Google Cloud Platform | GCloud | Google Cloud Services
Azure | Microsoft Azure | MS Azure | Azure Cloud
EC2 | Amazon EC2 | AWS EC2
S3 | Amazon S3 | AWS S3
!AWS Lambda | ~AWS Lambda | ~Amazon Lambda | Lambda | ~Lambda functions
Amazon ECS | AWS ECS | ECS | Elastic Container Service
Amazon EKS | AWS EKS | EKS | Elastic Kubernetes Service
AWS Fargate | Fargate
CloudFormation | AWS CloudFormation | CFN
CloudWatch | Amazon CloudWatch | AWS CloudWatch
AWS IAM | Amazon IAM
Amazon SQS | AWS SQS | SQS | Simple Queue Service
Amazon SNS | AWS SNS | SNS | Simple Notification Service
Amazon Kinesis | AWS Kinesis | Kinesis | Kinesis Data Streams
Route 53 | Route53 | Amazon Route 53 | AWS Route 53
API Gateway | AWS API Gateway | Amazon API Gateway
AWS Step Functions | Step Functions
SageMaker | Amazon SageMaker | AWS SageMaker | Sagemaker
!AWS Glue | ~AWS Glue | ~Amazon Glue | ~Glue ETL | ~Glue jobs
AWS CDK | CDK | Cloud Development Kit
CloudFront | Amazon CloudFront | AWS CloudFront
Amazon EMR | AWS EMR | Elastic MapReduce
Amazon Athena | AWS Athena
AWS Amplify | Amazon Amplify
Amazon Bedrock | AWS Bedrock
Amazon Cognito | AWS Cognito | Cognito
Amazon VPC | AWS VPC | VPC | Virtual Private Cloud
Amazon EventBridge | AWS EventBridge | EventBridge
AWS SAM | Serverless Application Model
Amazon ECR | AWS ECR | ECR
AWS Secrets Manager | Secrets Manager
AWS Certified Solutions Architect | AWS Solutions Architect Associate | AWS Certified Solutions Architect Associate | AWS SAA
AWS Certified Developer | AWS Developer Associate
Google Kubernetes Engine | GKE
Cloud Run | Google Cloud Run | GCP Cloud Run
Cloud Functions | Google Cloud Functions | GCP Cloud Functions
Google App Engine | App Engine | GAE
Compute Engine | Google Compute Engine | GCE
Google Cloud Storage | GCS | Cloud Storage
Pub/Sub | Google Pub/Sub | Cloud Pub/Sub | PubSub | GCP Pub/Sub
Dataflow | Google Dataflow | Cloud Dataflow
Dataproc | Google Dataproc | Cloud Dataproc
Vertex AI | Google Vertex AI | VertexAI
Cloud SQL | Google Cloud SQL
Bigtable | Cloud Bigtable | Google Bigtable
Google Cloud Composer | Cloud Composer
Azure Functions
Azure DevOps | VSTS | Azure Pipelines | Azure Repos | Azure Boards | TFS | Team Foundation Server
AKS | Azure Kubernetes Service
Azure Data Factory | ADF
Azure Synapse | Synapse Analytics | Azure Synapse Analytics
Azure Blob Storage | Azure Storage | Blob Storage
Azure SQL | Azure SQL Database
Azure Active Directory | Azure AD | Entra ID | Microsoft Entra ID | AAD | Microsoft Entra
Azure App Service | Azure Web Apps
Azure Machine Learning | Azure ML
Azure OpenAI | Azure OpenAI Service
Azure Databricks
Azure Logic Apps | Logic Apps
Azure Service Bus | Service Bus
Azure Event Hubs | Event Hubs
Azure Key Vault | Key Vault
ARM Templates | Azure Resource Manager
Azure Bicep | Bicep templates
AZ-900 | Azure Fundamentals
AZ-104 | Azure Administrator
Heroku
DigitalOcean | Digital Ocean
Vercel
Netlify
Cloudflare | Cloudflare Workers | Cloudflare Pages
Linode | Akamai Cloud
OpenStack
IBM Cloud
Oracle Cloud | Oracle Cloud Infrastructure | OCI
Alibaba Cloud | Aliyun
Railway.app
Fly.io
Render.com
VMware | VMware vSphere | vSphere | ESXi | vCenter
Hyper-V | HyperV
Cloud Computing | Cloud Technologies | Cloud Platforms | Cloud Services
Cloud Architecture | Cloud Solutions Architecture | Cloud Design
Multi-Cloud | Multicloud | Hybrid Cloud
Cloud Migration | Cloud Migrations
Cloud Cost Optimization | FinOps

# devops
Docker | Docker containers | Dockerfile | Dockerfiles | Docker Engine
Docker Compose | docker-compose | Compose files
Docker Swarm
Kubernetes | k8s | K8s | kube | Kubernetes cluster | Kubernetes clusters | K8S
!Helm | ~Helm charts | ~Helm chart | HELM | ~Helm 3
OpenShift | Red Hat OpenShift | OpenShift Container Platform
Terraform | HashiCorp Terraform | Terraform Cloud | Terraform Enterprise | TF modules
Ansible | Ansible Tower | Ansible playbooks | AWX
!Puppet | ~Puppet Enterprise | ~Puppet Labs
!Chef | ~Chef Infra | ~Chef Automate | ~Opscode Chef
SaltStack | Salt Stack
Pulumi
HashiCorp Packer | Packer.io
!Vagrant | ~HashiCorp Vagrant
HashiCorp Consul | Consul service mesh
HashiCorp Vault | Vault secrets
!Jenkins | ~Jenkins CI | ~Jenkins pipelines | ~Jenkins pipeline | ~Jenkinsfile | JENKINS
GitHub Actions | GH Actions | GitHub Workflows
GitLab CI | GitLab CI/CD | GitLab Pipelines | GitLab Runner | GitLab-CI
CircleCI | Circle CI
Travis CI | TravisCI
TeamCity
Atlassian Bamboo | Bamboo CI
ArgoCD | Argo CD | Argo-CD
Argo Workflows
FluxCD | Flux CD
Spinnaker
Tekton
Buildkite
CI/CD | CI/CD pipelines | CICD | CI-CD | CI/CD pipeline | Continuous Integration | Continuous Delivery | Continuous Deployment | Continuous Integration/Continuous Deployment | Continuous Integration/Continuous Delivery | CI CD
DevOps | Dev Ops | DevOps practices
DevSecOps
Site Reliability Engineering | SRE | Site Reliability
GitOps
Infrastructure as Code | IaC | Infrastructure-as-Code
Prometheus
Grafana
Datadog | DataDog
New Relic | NewRelic
Splunk
ELK Stack | ELK | Elastic Stack
Logstash
Kibana
Fluentd | Fluent Bit
Jaeger
OpenTelemetry | OTel
Zipkin
PagerDuty
!Sentry | ~Sentry.io | SENTRY
Nagios
Zabbix
Istio
Linkerd
!Envoy | ~Envoy Proxy
Service Mesh
Load Balancing | Load Balancers | Load Balancer | ELB | ALB
HAProxy
Traefik
Observability | Monitoring and Observability
Containerization | Containerisation | Containerized applications
Linux | GNU/Linux | Linux OS | Linux systems
Unix | UNIX | Unix systems
Ubuntu | Ubuntu Linux
CentOS
Red Hat Enterprise Linux | RHEL | Red Hat Linux | RedHat
Debian
Fedora
Arch Linux
Windows Server | Windows Server 2016 | Windows Server 2019 | Windows Server 2022
Active Directory | AD DS | Windows Active Directory
Git | Git version control | Git/GitHub
GitHub | Github
GitLab | Gitlab
Bitbucket | BitBucket
SVN | Subversion | Apache Subversion
!Mercurial | ~Mercurial SCM
Version Control | Version Control Systems | VCS | Source Control
JFrog Artifactory | Artifactory | JFrog
Nexus Repository | Sonatype Nexus
SonarQube | SonarCloud | SonarLint
Snyk
Dependabot
!GNU Make | ~Makefile | ~Makefiles | ~GNU Make
CMake
Bazel
!Nix | ~NixOS | ~Nix flakes
System Administration | Sysadmin | Systems Administration | Linux Administration | Linux System Administration
Release Management | Release Engineering
Incident Management | On-call | On-Call Rotation
Chaos Engineering
Capacity Planning
Disaster Recovery | DR planning | Business Continuity | Business Continuity Planning | BCP
Backup and Recovery | Backup & Recovery
Kubernetes Operators
Karpenter
!Rancher | ~Rancher Kubernetes | ~Rancher RKE
Podman
containerd
Cron | Cron jobs | Crontab
Systemd

# networking
Computer Networking | Network Engineering | Networking fundamentals
Network Administration | Network Admin
TCP/IP | TCP | TCP-IP
DNS | Domain Name System
DHCP
HTTP | HTTPS | HTTP/2 | HTTP/3
VPN | Virtual Private Network | IPsec
BGP
OSPF
Cisco Networking | Cisco IOS | Cisco Routers | Cisco Switches
CCNA | Cisco Certified Network Associate
CCNP | Cisco Certified Network Professional
LAN/WAN | LAN | WAN
VLANs | VLAN
SD-WAN | SDWAN
Firewalls | Firewall | Firewall Configuration | Palo Alto Firewalls | Fortinet
Wi-Fi | WiFi | Wireless Networking | WLAN
CDN | Content Delivery Network | Content Delivery Networks
Network Protocols
Socket Programming
Wireshark

# data
Pandas | pandas library
NumPy | Numpy
SciPy | Scipy
Matplotlib | matplotlib
Seaborn
Plotly
Plotly Dash | Dash Plotly
Jupyter | Jupyter Notebook | Jupyter Notebooks | JupyterLab | Jupyter Lab | IPython
Google Colab | Colab | Colaboratory
!Spark | ~Apache Spark | ~Spark SQL | ~Spark Streaming | SPARK | ~Spark MLlib | ~Spark Structured Streaming | ~Apache Spark SQL
PySpark | Py Spark
Hadoop | Apache Hadoop | HDFS | Hadoop Ecosystem
MapReduce | Map Reduce
!Airflow | ~Apache Airflow | ~Airflow DAGs | AIRFLOW | ~Amazon MWAA | ~MWAA
!Luigi | ~Spotify Luigi
!Prefect | ~Prefect Cloud
Dagster
!dbt | ~data build tool | ~dbt Cloud | ~dbt Core | DBT Cloud | ~dbt models
Fivetran
Airbyte
Talend
Informatica | Informatica PowerCenter
Apache NiFi | NiFi
!Apache Beam | ~Apache Beam | Beam SDK
Apache Flink | Flink
Apache Storm
Databricks | Databricks Lakehouse | Databricks Platform
ETL | ELT | ETL pipelines | ETL pipeline | Extract Transform Load | ETL/ELT | ETL processes | ETL development
Data Pipelines | Data Pipeline | Data Pipelining
Data Warehousing | Data Warehouse | DWH | Data Warehouses | Enterprise Data Warehouse | EDW
Data Lakes | Data Lake | Data Lakehouse | Lakehouse
Data Engineering
Data Modeling | Data Modelling | Dimensional Modeling | Dimensional Modelling | Star Schema | Snowflake Schema
Data Analysis | Data Analytics | Data Analyses | Analyzing data | Data Analysing | Data Analyzing
Data Visualization | Data Visualisation | Data Viz | DataViz | Data Visualizations
Data Science
Data Mining
Data Governance
Data Quality | Data Validation
Data Cleaning | Data Cleansing | Data Wrangling | Data Munging | Data Preparation
Big Data | Big Data Analytics
Statistics | Statistical Analysis | Statistical Modeling | Statistical Modelling | Applied Statistics
A/B Testing | AB Testing | Split Testing | A/B Tests | A/B testing | AB Tests | Experimentation | A/B Experiments
Hypothesis Testing
Regression Analysis | Regression Modeling | Linear Regression | Logistic Regression
Time Series Analysis | Time Series | Time-Series Analysis | Time Series Forecasting | Time-Series Forecasting
Forecasting | Demand Forecasting | Financial Forecasting | Sales Forecasting
Predictive Modeling | Predictive Analytics | Predictive Modelling
Tableau | Tableau Desktop | Tableau Server | Tableau Prep | Tableau Public
Power BI | PowerBI | Microsoft Power BI | Power BI Desktop | MS Power BI
!Looker | ~Looker ML | ~LookML | LOOKER
Looker Studio | Google Data Studio | Data Studio | Google Looker Studio
Qlik | QlikView | Qlik Sense | QlikSense
Metabase
!Apache Superset | ~Apache Superset | Superset
Redash
Sisense
MicroStrategy
!Excel | ~Microsoft Excel | ~MS Excel | EXCEL | ~Advanced Excel | ~Excel Spreadsheets | ~Excel Modeling | ~Excel Macros
Google Sheets | Google Spreadsheets | GSheets
Pivot Tables | PivotTables | Pivot Table | Pivot tables
VLOOKUP | XLOOKUP | HLOOKUP | Index Match
Power Query | PowerQuery | M language
DAX | Data Analysis Expressions
Power Pivot | PowerPivot
SPSS | IBM SPSS | SPSS Statistics
Stata | STATA
Alteryx
KNIME
RapidMiner
Google Analytics | GA4 | Universal Analytics | Google Analytics 4 | GA 4
Mixpanel
!Amplitude | ~Amplitude Analytics
Segment.io | Twilio Segment
Heap Analytics
Hotjar
Adobe Analytics | Omniture | SiteCatalyst
Polars
Dask
Apache Arrow | PyArrow
!Business Intelligence | ~Business Intelligence | BI | ~BI tools | ~BI reporting | ~BI development
Data Entry
Web Scraping | Web Crawling | Web Scrapers | Web Scraper | Screen Scraping
BeautifulSoup | Beautiful Soup | BS4 | bs4
Scrapy
ggplot2 | ggplot
dplyr
tidyverse | Tidyverse
!Shiny | ~R Shiny | ~RShiny | ~Shiny apps | ~Shiny Dashboard
Data Strategy
Master Data Management | MDM
Data Catalog | Data Catalogs | Data Cataloging
Data Lineage
Data Integration
Data Migration
Streaming Data | Stream Processing | Real-time Data Processing | Real-Time Streaming
Change Data Capture | Debezium
Reporting Dashboards | Dashboards | Dashboard Development | Dashboarding
KPI Tracking | KPI Reporting | KPI Dashboards
Econometrics
Quantitative Analysis | Quant Analysis | Quantitative Research
Survey Design | Survey Analysis | Qualtrics
Geospatial Analysis | GIS | ArcGIS | QGIS
Operations Research | Mathematical Optimization | Linear Programming
Cohort Analysis
Customer Segmentation | Market Segmentation
Churn Analysis | Churn Prediction
Marketing Mix Modeling | MMM | Media Mix Modeling
Attribution Modeling | Marketing Attribution | Multi-Touch Attribution
Product Analytics
Data Storytelling
Great Expectations
Apache Kafka Connect | Kafka Connect

# ml
!Machine Learning | ~Machine Learning | ML | ~Machine-Learning | ~ML models | ~ML engineering | ~ML algorithms | ~Applied Machine Learning
Deep Learning | Deep Neural Networks | DNN | DNNs | Deep-Learning
NLP | Natural Language Processing | Natural-Language Processing | Natural Language Understanding | NLU
Computer Vision | Machine Vision | Image Recognition
!Artificial Intelligence | ~Artificial Intelligence | AI | A.I. | ~AI/ML | ~Applied AI
Generative AI | GenAI | Gen AI | Generative Artificial Intelligence | Gen-AI
!Large Language Models | ~Large Language Models | ~Large Language Model | LLMs | LLM | ~LLM applications | ~LLM fine-tuning | ~LLM Ops | ~LLMOps
Prompt Engineering | Prompt Design
!RAG | ~Retrieval-Augmented Generation | ~Retrieval Augmented Generation | ~RAG pipelines | ~RAG pipeline
LangChain | Lang Chain | LangGraph
LlamaIndex | Llama Index | GPT Index
Hugging Face | HuggingFace | Hugging Face Transformers | HF Transformers | Huggingface | Hugging Face Hub
OpenAI API | OpenAI | OpenAI GPT | GPT-4 | GPT-3 | GPT-4o | ChatGPT API
Anthropic Claude API | Claude API | Anthropic API
PyTorch | Pytorch | PyTorch Geometric
PyTorch Lightning | Lightning AI
TensorFlow | Tensorflow | TensorFlow 2 | TF2 | Tensor Flow | TensorFlow 2.x
TensorFlow Lite | TFLite | TF Lite
Keras
scikit-learn | sklearn | scikit learn | Scikit-Learn | SciKit-Learn | Scikit | scikitlearn
XGBoost | XG Boost
LightGBM | Light GBM
CatBoost
!JAX | ~Google JAX
OpenCV | Open CV | OpenCV2 | cv2
!YOLO | ~YOLOv5 | ~YOLOv8 | ~YOLOv7 | ~YOLOv3 | ~YOLOv4 | ~YOLOv11
spaCy | Spacy
NLTK
Gensim
!BERT | ~RoBERTa | ~DistilBERT | ~BERT models
Word2Vec | GloVe embeddings | FastText
Reinforcement Learning | Deep Reinforcement Learning | RLHF
Supervised Learning
Unsupervised Learning
Neural Networks | Neural Network | Artificial Neural Networks | ANNs
!Convolutional Neural Networks | ~Convolutional Neural Networks | ~Convolutional Neural Network | CNN | CNNs | ~ConvNets
!Recurrent Neural Networks | ~Recurrent Neural Networks | ~Recurrent Neural Network | RNN | RNNs
LSTM | LSTMs | Long Short-Term Memory
Transformers architecture | Transformer models | Transformer architecture | Transformer Models
GANs | Generative Adversarial Networks | GAN | Generative Adversarial Network
Diffusion Models | Stable Diffusion | Diffusion models
MLOps | ML Ops | Machine Learning Operations
MLflow | ML flow | MLFlow
Kubeflow
Weights & Biases | W&B | wandb | Weights and Biases
ONNX | ONNX Runtime
TensorRT
NVIDIA Triton | Triton Inference Server
Model Deployment | Model Serving | ML Model Deployment
Feature Engineering | Feature Selection | Feature Extraction
Feature Stores | Feature Store | Feast feature store
Recommender Systems | Recommendation Systems | Recommendation Engines | Recommendation Engine | Recommender System | Recommendation System
Anomaly Detection | Outlier Detection | Fraud Detection
Classification Models | Classification Algorithms
Clustering | K-Means | K-means Clustering | Clustering Algorithms
Speech Recognition | Automatic Speech Recognition | Speech-to-Text
Text-to-Speech | TTS | Speech Synthesis
Image Processing | Image Analysis
Object Detection | Image Segmentation | Semantic Segmentation | Instance Segmentation
Sentiment Analysis | Opinion Mining
Named Entity Recognition | NER
Text Classification | Document Classification
Topic Modeling | Topic Modelling | LDA
Bayesian Statistics | Bayesian Inference | Bayesian Methods | Bayesian Modeling
Semantic Search | Vector Search | Similarity Search
Information Retrieval
Knowledge Graphs | Knowledge Graph
Graph Neural Networks | GNN | GNNs
AutoML | Auto ML
Embeddings | Text Embeddings | Vector Embeddings | Sentence Transformers | Sentence-Transformers
Fine-Tuning LLMs | LoRA | QLoRA | PEFT | Model Fine-tuning
AI Agents | Agentic AI | Autonomous Agents | LLM Agents | Multi-Agent Systems
Explainable AI | XAI | SHAP | LIME explanations
Ensemble Methods | Random Forest | Random Forests | Gradient Boosting | Decision Trees
Support Vector Machines | SVM | SVMs
Natural Language Generation | NLG
Optical Character Recognition | OCR | Tesseract
Data Labeling | Data Annotation | Labelbox | Label Studio
Model Evaluation | Model Validation | Cross-Validation
Hyperparameter Tuning | Hyperparameter Optimization | Optuna
Statistical Learning
Pattern Recognition
Ollama
vLLM
GLiNER
Gradio
Streamlit
CrewAI
AutoGen
Semantic Kernel
Model Context Protocol | MCP servers

# testing
Unit Testing | Unit Tests | Unit Test
Integration Testing | Integration Tests
End-to-End Testing | E2E Testing | E2E | End to End Testing | E2E Tests | End-to-End Tests
Test Automation | Automated Testing | Automation Testing | Test Automation Frameworks
Manual Testing
!Quality Assurance | ~Quality Assurance | QA | ~QA Testing | ~Software Quality Assurance | ~QA Automation
TDD | Test-Driven Development | Test Driven Development
BDD | Behavior-Driven Development | Behaviour-Driven Development | Behavior Driven Development
Jest | Jest.js
!Mocha | ~Mocha.js | ~MochaJS
!Jasmine | ~Jasmine.js | ~JasmineJS
!Cypress | ~Cypress.io | CYPRESS
!Playwright | ~Playwright Test | ~Microsoft Playwright
Selenium | Selenium WebDriver | WebDriver | Selenium Grid
Puppeteer
pytest | PyTest | py.test | Pytest
unittest
JUnit | JUnit 5 | JUnit5 | Junit
TestNG
Mockito
RSpec
!Cucumber | ~Cucumber BDD | ~Gherkin
!Postman | ~Postman API | ~Postman Collections | POSTMAN
SoapUI | Soap UI
JMeter | Apache JMeter
LoadRunner | Micro Focus LoadRunner
Gatling
k6 | Grafana k6
Appium
Vitest
React Testing Library | Testing Library
Enzyme.js | Enzyme testing
XCTest | XCUITest
Robot Framework
Performance Testing | Load Testing | Stress Testing
Regression Testing
API Testing
TestRail
Katalon | Katalon Studio
Android Espresso | Espresso UI testing
Contract Testing | Pact testing | Consumer-Driven Contracts
Mutation Testing
Property-Based Testing | Hypothesis testing library
Test Planning | Test Plans | Test Cases | Test Case Design
Smoke Testing
User Acceptance Testing | UAT

# security
Cybersecurity | Cyber Security | Cyber-security
Information Security | InfoSec | IT Security
Network Security
Application Security | AppSec | Web Application Security
Cloud Security
Penetration Testing | Pen Testing | Pentesting | Pentest | Penetration Tests | Ethical Hacking
Vulnerability Assessment | Vulnerability Management | Vulnerability Scanning
SIEM | Security Information and Event Management
Security Operations | SOC | Security Operations Center | SecOps
Incident Response | Security Incident Response
Threat Modeling | Threat Modelling
Threat Intelligence | Threat Hunting
OWASP | OWASP Top 10
Burp Suite | BurpSuite
Metasploit
Nmap
Kali Linux
Cryptography | Encryption
PKI | Public Key Infrastructure
Zero Trust | Zero Trust Architecture
IAM | Identity and Access Management | Identity Management | Access Management
Okta
CrowdStrike | CrowdStrike Falcon
ISO 27001 | ISO/IEC 27001
SOC 2 | SOC2 | SOC 2 Type II
GDPR | General Data Protection Regulation
HIPAA
PCI DSS | PCI-DSS | PCI Compliance
NIST Cybersecurity Framework | NIST CSF | NIST 800-53 | NIST
CISSP
CEH | Certified Ethical Hacker
CompTIA Security+ | Security+ | Security Plus
CompTIA A+
CompTIA Network+ | Network+
CISM
OSCP
Malware Analysis | Reverse Engineering
Digital Forensics | Computer Forensics
Single Sign-On | SSO
Multi-Factor Authentication | 2FA | Two-Factor Authentication
Endpoint Security | EDR | Endpoint Detection and Response
Data Privacy | Privacy Compliance | CCPA
Security Audits | Security Auditing
Secure Coding | Secure Software Development
DLP | Data Loss Prevention
Intrusion Detection | IDS/IPS | IDS | IPS
SOX Compliance | Sarbanes-Oxley | SOX 404
FedRAMP
Security Clearance

# tool
Jira | JIRA | Atlassian Jira | Jira Software | Jira Service Management
!Confluence | ~Atlassian Confluence | CONFLUENCE
Trello
!Asana | ~Asana project management
!Notion | ~Notion.so | ~Notion AI
Monday.com
ClickUp
!Slack | ~Slack API | SLACK
Microsoft Teams | MS Teams
Microsoft Office | MS Office | Microsoft Office Suite | Office 365 | Microsoft 365 | M365 | O365 | MS Office Suite
Microsoft Word | MS Word
PowerPoint | Microsoft PowerPoint | MS PowerPoint | Powerpoint
Microsoft Outlook | MS Outlook
Microsoft Project | MS Project
Visio | Microsoft Visio | MS Visio
SharePoint | Microsoft SharePoint | Sharepoint | SharePoint Online
Power Automate | Microsoft Flow | Microsoft Power Automate
Power Apps | PowerApps | Microsoft Power Apps
Power Platform | Microsoft Power Platform
Google Workspace | G Suite | GSuite | Google Docs | Google Suite | Google Drive
VS Code | Visual Studio Code | VSCode
Visual Studio
IntelliJ IDEA | IntelliJ | Intellij
!Eclipse | ~Eclipse IDE
PyCharm
Xcode
Android Studio
!Vim | ~Neovim | ~NeoVim | VIM
Emacs
npm | NPM
!Yarn | ~Yarn package manager
pnpm
Conda | Anaconda | Miniconda
Airtable
Zapier
Make.com | Integromat
n8n
HubSpot | Hubspot | HubSpot CRM
Salesforce | SFDC | Salesforce CRM | Salesforce.com | Salesforce Sales Cloud | Salesforce Service Cloud
Zendesk
!Intercom | ~Intercom.io
Freshdesk
ServiceNow | Service Now
!SAP | ~SAP ERP | ~S/4HANA | ~SAP ECC | ~SAP FICO | ~SAP MM | ~SAP SD
SAP HANA | SAP S/4 HANA
NetSuite | Oracle NetSuite
Oracle E-Business Suite | Oracle EBS
QuickBooks | QuickBooks Online | QBO | Intuit QuickBooks
Xero
!Workday | ~Workday HCM | ~Workday HRIS | WORKDAY
BambooHR
ADP | ADP Workforce Now
Greenhouse ATS
Lever ATS
Applicant Tracking Systems | ATS
Marketo | Adobe Marketo
Mailchimp | MailChimp
Hootsuite
Sprout Social
Google Ads | Google AdWords | AdWords
Facebook Ads | Meta Ads | Facebook Ads Manager | Meta Ads Manager
LinkedIn Ads | LinkedIn Campaign Manager
SEMrush | Semrush
Ahrefs
Moz Pro
Screaming Frog
Google Tag Manager | Tag Manager
Google Search Console | Search Console
Canva
Figma | Figma Design | FigJam
!Sketch | ~Sketch App | ~Sketch.app | SKETCH
Adobe XD
Adobe Photoshop | Photoshop | Adobe PhotoShop
!Adobe Illustrator | ~Adobe Illustrator | Illustrator
Adobe InDesign | InDesign
Adobe Premiere Pro | Premiere Pro | Adobe Premiere
!Adobe After Effects | ~Adobe After Effects | After Effects | AFTER EFFECTS
Adobe Creative Suite | Adobe Creative Cloud | Adobe CC | Creative Cloud | Adobe Suite
Adobe Lightroom | Lightroom
Adobe Acrobat | Acrobat Pro
Final Cut Pro | Final Cut | FCPX
DaVinci Resolve | Davinci Resolve
!Blender | ~Blender 3D | BLENDER
Autodesk Maya | Maya 3D
3ds Max | 3D Studio Max | Autodesk 3ds Max
AutoCAD | Autocad | Auto CAD
SolidWorks | Solidworks
Revit | Autodesk Revit
Fusion 360 | Autodesk Fusion 360
CATIA
ANSYS | Ansys
!Unity | ~Unity3D | ~Unity 3D | ~Unity Engine | ~Unity game engine | UNITY
Unreal Engine | UE4 | UE5 | Unreal Engine 5 | Unreal Engine 4
Godot | Godot Engine
InVision | InVision Studio
Zeplin
!Framer | ~Framer Motion | ~Framer.com
Miro | Miro Board
Lucidchart | Lucid Chart
Balsamiq
Axure | Axure RP
Webflow
!Procreate | ~Procreate app
Simulink
LabVIEW
Arduino
Raspberry Pi
!LaTeX | LATEX | ~Overleaf
Bloomberg Terminal | Bloomberg Professional
Calendly
DocuSign
Tally ERP | Tally Prime | TallyPrime
SAP Concur | Concur Expense

# design
UI Design | UI | User Interface Design | UI design | User Interface | UI Development
UX Design | UX | User Experience Design | User Experience | UX design
User Research | UX Research | User Interviews | Design Research
Usability Testing | Usability Studies | User Testing
Wireframing | Wireframes | Wireframe
Prototyping | Rapid Prototyping | Prototypes | Interactive Prototypes
Interaction Design | IxD
Visual Design
Graphic Design | Graphic Designing
Product Design
Design Systems | Design System | Component Libraries | Component Library
Information Architecture
Typography
Branding | Brand Identity | Brand Design | Visual Identity
Motion Design | Motion Graphics
Web Design | Website Design
Human-Centered Design | Human Centered Design | User-Centered Design | User Centered Design | UCD
Customer Journey Mapping | Journey Mapping | User Journey Mapping | User Journeys | Customer Journeys
Persona Development | User Personas | Personas
Video Editing | Video Production
3D Modeling | 3D Modelling | 3D Design
Illustration | Digital Illustration
Logo Design
Print Design
Mobile UI Design | Mobile Design | App Design
Heuristic Evaluation
Card Sorting
Design Critique | Design Reviews
Storyboarding | Storyboards
Photo Editing | Photo Retouching | Image Editing
Animation | 2D Animation | 3D Animation
Packaging Design
Industrial Design

# methodology
Agile | Agile Methodology | Agile Methodologies | Agile Development | Agile Software Development | Agile Practices | Agile Project Management
Scrum | Scrum Methodology | Scrum Framework
Kanban
Lean Methodology | Lean Principles | Lean Startup | Lean Thinking
Waterfall | Waterfall Methodology | Waterfall Model
!SAFe | ~Scaled Agile Framework | ~Scaled Agile
Six Sigma | Lean Six Sigma | 6 Sigma | Six Sigma Green Belt | Six Sigma Black Belt | Lean Six Sigma Green Belt | Lean Six Sigma Black Belt
ITIL | ITIL v4 | ITIL Foundation
PRINCE2 | Prince2
PMP | Project Management Professional
CAPM
Certified ScrumMaster | Certified Scrum Master | PSM | Professional Scrum Master
CSPO | Certified Scrum Product Owner | PSPO
Design Thinking
OKRs | OKR | Objectives and Key Results
Sprint Planning | Sprint Retrospectives | Retrospectives | Sprint Reviews
Pair Programming | Mob Programming
Code Review | Code Reviews | Peer Code Review
Object-Oriented Programming | OOP | Object Oriented Programming | Object-Oriented Design | OOD | Object Oriented Design
Functional Programming
Design Patterns | Software Design Patterns | Gang of Four
!SOLID Principles | ~SOLID Principles | SOLID | ~SOLID principles
Data Structures | Data Structures and Algorithms | DSA | Data Structures & Algorithms | Algorithms and Data Structures
Algorithms | Algorithm Design
System Design | Systems Design | High-Level Design | Low-Level Design | HLD | LLD
Distributed Systems | Distributed Computing
Software Architecture | Solution Architecture | Solutions Architecture | Systems Architecture
Domain-Driven Design | DDD | Domain Driven Design
Clean Architecture | Hexagonal Architecture | Clean Code
Multithreading | Multi-threading | Concurrency | Concurrent Programming | Parallel Programming | Parallel Computing
Asynchronous Programming | Async Programming | async/await
Event Sourcing | CQRS
Technical Writing | Technical Documentation | API Documentation
SDLC | Software Development Life Cycle | Software Development Lifecycle
Root Cause Analysis | RCA
Kaizen
Continuous Improvement
Requirements Gathering | Requirements Analysis | Requirements Elicitation | Requirement Gathering | Requirements Engineering
User Stories | User Story | Acceptance Criteria
Backlog Management | Backlog Grooming | Backlog Refinement | Backlog Prioritization
Debugging | Troubleshooting
Performance Optimization | Performance Tuning | Code Optimization
Embedded Systems | Embedded Software | Embedded C | Embedded Programming
Firmware Development | Firmware
RTOS | Real-Time Operating Systems | FreeRTOS
IoT | Internet of Things | IIoT
Blockchain | Blockchain Development | Distributed Ledger
Smart Contracts | Smart Contract
Web3 | Web 3.0
Ethereum
Robotics
ROS | Robot Operating System | ROS2
PLC Programming | PLC | PLCs | Programmable Logic Controllers
SCADA
!CAD | ~Computer-Aided Design | ~Computer Aided Design | ~CAD/CAM
Game Development | Game Design | Gamedev
Virtual Reality | VR | AR/VR | Augmented Reality | XR | Mixed Reality
Computer Graphics
Compilers | Compiler Design
Operating Systems | OS Internals
Low-Latency Systems | Low Latency | High-Frequency Trading | HFT
High Availability | Fault Tolerance
Scalable Systems | Horizontal Scaling | Scalable Architecture
Linux Kernel | Kernel Development
Signal Processing | DSP | Digital Signal Processing
Control Systems
Numerical Methods | Scientific Computing | High Performance Computing | HPC
Accessibility Testing
Internationalization | i18n | Localization | l10n
Code Refactoring | Refactoring
Legacy Modernization | Legacy System Migration

# business
Product Management | Product Mgmt | Product Ownership | Product Lifecycle Management | Product Lifecycle | PLM
Product Strategy | Product Vision
Product Roadmap | Product Roadmaps | Roadmapping | Roadmap Planning | Product Roadmapping
Product Marketing | Product Positioning
Product Discovery | Customer Discovery
Product-Led Growth | PLG | Product Led Growth
Go-to-Market Strategy | Go-to-Market | GTM Strategy | Go To Market | GTM Planning
Project Management | Project Mgmt | Project Planning | Project Coordination
Program Management | Programme Management | Portfolio Management | PMO
Stakeholder Management | Stakeholder Engagement | Stakeholder Communication | Stakeholder Relations | Managing Stakeholders | Stakeholder Alignment
SEO | Search Engine Optimization | Search Engine Optimisation | Technical SEO | On-page SEO | Off-page SEO | Local SEO
SEM | Search Engine Marketing | Paid Search
PPC | Pay-Per-Click | Pay Per Click | PPC Advertising | PPC Campaigns
Digital Marketing | Online Marketing | Internet Marketing
Content Marketing | Content Strategy
Email Marketing | Email Campaigns | Lifecycle Marketing | CRM Marketing
Social Media Marketing | SMM | Social Media Advertising
Social Media Management | Social Media Strategy | Community Management
Marketing Automation
Copywriting | Copy Writing | Ad Copy
Content Writing | Content Creation | Blogging | Blog Writing
Growth Marketing | Growth Hacking | Growth Strategy
Performance Marketing | Paid Media | Paid Social | Paid Acquisition
Affiliate Marketing
Influencer Marketing
Brand Management | Brand Strategy | Brand Marketing
Market Research | Market Analysis | Marketing Research | Market Sizing | TAM Analysis
Competitive Analysis | Competitor Analysis | Competitive Intelligence | Competitive Research
Business Analysis | Business Analytics | Business Requirements | BRD
Business Development | BizDev | Biz Dev
B2B Sales | B2B | Enterprise Sales | B2B SaaS Sales | SaaS Sales
B2C Sales | B2C | Retail Sales
Inside Sales | Outbound Sales | Cold Calling | Cold Outreach | Prospecting
Account Management | Key Account Management | KAM | Strategic Accounts
Lead Generation | Lead Gen | Demand Generation | Demand Gen
CRM | Customer Relationship Management | CRM Systems | CRM Software
Negotiation | Negotiations | Contract Negotiation | Contract Negotiations | Negotiation Skills
Customer Success | Customer Success Management | Client Success
Customer Service | Customer Support | Client Service | Client Services | Customer Care
Sales Strategy | Sales Planning | Sales Management
Sales Operations | Sales Ops | Revenue Operations | RevOps
Pipeline Management | Sales Pipeline | Sales Pipeline Management
Solution Selling | Consultative Selling | Value Selling | SPIN Selling | MEDDIC | MEDDPICC | Challenger Sale
Financial Modeling | Financial Modelling | Financial Models | 3-Statement Modeling | DCF Modeling | DCF
Financial Analysis | Financial Statement Analysis | Financial Reporting
Budgeting | Budget Management | Budget Planning | Budget Forecasting
FP&A | Financial Planning and Analysis | Financial Planning & Analysis | Financial Planning
Accounting | Financial Accounting | Managerial Accounting | Cost Accounting
Bookkeeping | Book Keeping
Accounts Payable | Accounts Receivable | AP/AR | Accounts Payable/Receivable
GAAP | US GAAP | U.S. GAAP
IFRS
Auditing | Internal Audit | External Audit | Internal Auditing | Financial Auditing
Tax Preparation | Taxation | Tax Planning | Tax Compliance
Valuation | Company Valuation | Business Valuation
Due Diligence
M&A | Mergers and Acquisitions | Mergers & Acquisitions
Investment Analysis | Investment Research | Equity Research
Portfolio Analysis | Asset Management | Wealth Management
Risk Management | Risk Assessment | Risk Analysis | Enterprise Risk Management | ERM
Regulatory Compliance | Compliance Management | AML | KYC | Anti-Money Laundering
Supply Chain Management | Supply Chain | Supply Chain Operations | Supply Chain Planning
Logistics | Logistics Management | Transportation Management
Procurement | Purchasing | Strategic Sourcing | Sourcing Strategy
Inventory Management | Inventory Control | Stock Management
Vendor Management | Supplier Management | Vendor Relations | Supplier Relationship Management
Operations Management | Business Operations | Operations Strategy
Process Improvement | Process Optimization | Business Process Improvement | Process Re-engineering | BPR
Business Process Modeling | BPMN | Process Mapping | Business Process Management | BPM
Change Management | Organizational Change Management | OCM | Organizational Change
Strategic Planning | Strategy Development | Corporate Strategy
Business Strategy | Strategic Thinking | Business Planning
Management Consulting | Strategy Consulting
Recruiting | Recruitment | Talent Acquisition | Technical Recruiting | Full-Cycle Recruiting | Full Cycle Recruiting
Talent Sourcing | Candidate Sourcing | Boolean Search
Employer Branding
HRIS | Human Resources Information Systems
Payroll | Payroll Processing | Payroll Management
Employee Relations | Labor Relations
Performance Management | Performance Reviews | Performance Appraisals
Compensation and Benefits | Compensation & Benefits | Total Rewards | Benefits Administration
Training and Development | Learning and Development | L&D | Training & Development | Corporate Training
Employee Onboarding | New Hire Onboarding
HR Management | Human Resources | HR Operations | Human Resource Management | HRM
Diversity and Inclusion | DEI | Diversity, Equity and Inclusion | D&I
Public Speaking | Presentation Skills | Presentations
Team Leadership | People Management | Team Management | Team Building | Leading Teams
Mentoring | Mentorship | Coaching
Cross-Functional Collaboration | Cross-Functional Leadership | Cross-functional Teams | Cross-Team Collaboration
Event Management | Event Planning | Event Coordination
Public Relations | Media Relations | Press Relations
Grant Writing | Grant Management
Fundraising | Donor Relations | Capital Raising
Customer Experience | CX | Customer Experience Management
User Acquisition | Customer Acquisition
Pricing Strategy | Pricing Analysis | Pricing Models | Monetization Strategy
Marketing Analytics | Marketing Strategy | Marketing Planning
Web Analytics | Digital Analytics
Conversion Rate Optimization | Conversion Optimization | Landing Page Optimization
Quality Control | QC | Quality Management | Quality Management Systems | QMS
ISO 9001 | ISO 9001:2015
Lean Manufacturing | Manufacturing Processes
Production Planning | Production Scheduling
CPA | Certified Public Accountant
CFA | Chartered Financial Analyst | CFA Level I | CFA Level II | CFA Level III
Unit Economics
P&L Management | P&L | Profit and Loss | Profit & Loss | P&L Responsibility
Revenue Growth | Revenue Generation
Partnerships | Strategic Partnerships | Partner Management | Channel Partnerships | Alliance Management
Contract Management | Contract Administration
Customer Retention | Retention Strategy | Retention Marketing
Executive Communication | Executive Presentations | Board Presentations
Office Administration | Administrative Support | Office Management
Legal Research | Contract Drafting | Legal Writing
Healthcare Administration | Medical Billing | Medical Coding | ICD-10
Electronic Health Records | EHR | Epic Systems | Cerner
Clinical Research | Clinical Trials | GCP Guidelines
Real Estate | Property Management
E-commerce | Ecommerce | E-Commerce | eCommerce
Retail Management | Store Management | Merchandising | Visual Merchandising
Hospitality Management
Teaching | Curriculum Development | Instructional Design | Lesson Planning
"""

# Words that must never be a case-insensitive alias: ordinary English words,
# or tokens like "node" that collide with everyday prose.
FORBIDDEN_CI_ALIASES = {
    "go", "r", "c", "swift", "rust", "spark", "excel", "make", "react", "node", "express",
    "rest", "flask", "slack", "notion", "sketch", "unity", "blender", "framer", "helm",
    "chef", "puppet", "jenkins", "ruby", "julia", "dart", "groovy", "elixir", "apex",
    "bootstrap", "rollup", "gulp", "gatsby", "remix", "astro", "electron", "ionic",
    "expo", "flutter", "angular", "hive", "druid", "iceberg", "pinecone", "snowflake",
    "looker", "amplitude", "prefect", "luigi", "airflow", "workday", "confluence",
    "asana", "yarn", "vim", "eclipse", "cypress", "playwright", "jasmine", "cucumber",
    "envoy", "vagrant", "shiny", "superset", "lambda", "glue", "beam", "tailwind",
    "soap", "stripe", "sap", "safe", "solid", "rag", "yolo", "bert", "jax", "cad",
    "latex", "illustrator", "ml", "ai", "ts", "bi", "qa", "sas", "pug", "spring", "make",
    "lean", "word", "access", "outlook", "teams", "dash", "sales", "storybook",
    "leaflet", "handlebars", "retrofit", "gin", "apollo", "drizzle", "temporal", "bun",
    "amplify", "bicep", "sentry", "mercurial", "hg", "sonar", "nix", "rancher", "shell",
    "cisco", "arrow", "cdc", "glove", "feast", "mcp", "mocha", "postman", "pact", "mfa",
    "sox", "intercom", "hana", "procreate", "bloomberg", "tally", "concur", "csm", "oops",
    "cro", "spa", "spas", "dom", "after effects", "elm", "crystal", "loom", "gusto",
    "containers", "scalability", "onboarding", "kpis", "swagger", "maven", "cassandra",
}


def _variants(alias: str) -> list[str]:
    """Common capitalisations of an alias (for case-sensitive skills)."""
    title = " ".join(w[:1].upper() + w[1:] for w in alias.split(" "))
    return [alias, alias.lower(), alias.upper(), alias[:1].upper() + alias[1:], title]


def parse_table(table: str) -> list[dict]:
    entries: list[dict] = []
    category: str | None = None
    for lineno, raw in enumerate(table.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            category = line.lstrip("#").strip()
            continue
        if category is None:
            raise SystemExit(f"line {lineno}: skill before any '# category' header")
        case_sensitive = line.startswith("!")
        if case_sensitive:
            line = line[1:]
        parts = [p.strip() for p in line.split("|")]
        name, raw_aliases = parts[0], [p for p in parts[1:] if p]
        aliases: list[str] = []
        for a in raw_aliases:
            if a.startswith("~"):
                if not case_sensitive:
                    raise SystemExit(f"line {lineno}: '~' only makes sense on case-sensitive skills")
                aliases.extend(_variants(a[1:]))
            else:
                aliases.append(a)
        seen: set[str] = set()
        clean: list[str] = []
        for a in aliases:
            key = a if case_sensitive else a.lower()
            name_key = name if case_sensitive else name.lower()
            if key == name_key or key in seen:
                continue
            seen.add(key)
            clean.append(a)
        if not case_sensitive:
            bad = [a for a in [name, *clean] if a.lower() in FORBIDDEN_CI_ALIASES]
            if bad:
                raise SystemExit(f"line {lineno}: ambiguous word(s) {bad} need '!' (case-sensitive)")
        entries.append(
            {"name": name, "aliases": clean, "category": category, "case_sensitive": case_sensitive}
        )
    return entries


def main() -> int:
    entries = parse_table(TABLE)
    with OUT.open("w", encoding="utf-8", newline="\n") as fh:
        for e in entries:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")

    # Validate with the real loader so the shipped file can never drift from it.
    sys.path.insert(0, str(HERE.parent))
    from app.skills import SkillCatalog

    catalog = SkillCatalog.load(OUT)
    cats = catalog.categories()
    print(f"wrote {len(catalog)} skills to {OUT}")
    for cat, names in cats.items():
        print(f"  {cat:12s} {len(names)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
