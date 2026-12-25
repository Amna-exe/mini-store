pipeline {
    agent any

    triggers { githubPush() }

    parameters {
        booleanParam(name: 'RUN_CLEANUP', defaultValue: true,
                     description: 'Remove everything at the end of the pipeline')
        string(name: 'CLEANUP_DELAY_MINUTES', defaultValue: '10',
               description: 'How long to wait before cleaning up')
    }

    options {
        skipDefaultCheckout()
        disableConcurrentBuilds()
        timestamps()
    }

    stages {
        stage('Code Fetch') {
            steps {
                script {
                    def info = checkout scm
                    echo "Repository : ${info.GIT_URL}"
                    echo "Branch     : ${info.GIT_BRANCH}"
                    echo "Commit     : ${info.GIT_COMMIT}"
                }
                sh 'git log -1 --stat'
                sh 'git status'
                echo 'Checkout status: SUCCESS'
            }
        }

        stage('Code Build') {
            agent {
                docker {
                    image 'python:3.13-slim'
                    reuseNode true
                }
            }
            steps {
                script {
                    for (s in ['product-service', 'order-service', 'frontend']) {
                        stage("Build ${s}") {
                            sh """
                                python -m venv .venvs/${s}
                                .venvs/${s}/bin/pip install -q --no-cache-dir -r ${s}/requirements-dev.txt
                                .venvs/${s}/bin/pip check
                                .venvs/${s}/bin/python -m compileall -q ${s}
                            """
                        }
                    }
                }
            }
        }

        stage('Unit Tests') {
            agent {
                docker {
                    image 'python:3.13-slim'
                    reuseNode true
                }
            }
            steps {
                sh '''
                    rm -rf reports && mkdir reports
                    failed=0
                    for s in product-service order-service frontend; do
                        (cd $s && ../.venvs/$s/bin/python -m pytest --junitxml=../reports/$s.xml) || failed=1
                    done
                    exit $failed
                '''
            }
            post {
                always { junit 'reports/*.xml' }
            }
        }

        stage('Docker Images') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub',
                        usernameVariable: 'DOCKER_USER', passwordVariable: 'DOCKER_TOKEN')]) {
                    sh '''
                        for s in product-service order-service frontend; do
                            image="$DOCKER_USER/mini-store-$s"
                            docker build -t "$image:$BUILD_NUMBER" -t "$image:latest" "$s"
                        done

                        echo "$DOCKER_TOKEN" | docker login -u "$DOCKER_USER" --password-stdin
                        for s in product-service order-service frontend; do
                            image="$DOCKER_USER/mini-store-$s"
                            docker push "$image:$BUILD_NUMBER"
                            docker push "$image:latest"
                        done
                    '''
                }
            }
            post {
                always { sh 'docker logout' }
            }
        }

        stage('Functional Tests') {
            environment {
                DOCKERHUB = credentials('dockerhub')
                COMPOSE_FILE = 'docker-compose.test.yml'
            }
            steps {
                sh '''
                    rm -rf functional-reports && mkdir functional-reports
                    export HOST_USER="$(id -u):$(id -g)"
                    docker compose down -v --remove-orphans
                    docker compose build tests
                    docker compose run --rm tests
                '''
            }
            post {
                always {
                    sh '''
                        docker compose logs --no-color > functional-reports/containers.log || true
                        docker compose down -v --remove-orphans || true
                    '''
                    junit testResults: 'functional-reports/results.xml', allowEmptyResults: true
                    archiveArtifacts artifacts: 'functional-reports/*', allowEmptyArchive: true
                    publishHTML([reportName: 'Selenium Report', reportDir: 'functional-reports',
                                 reportFiles: 'index.html', keepAll: true,
                                 alwaysLinkToLastBuild: true, allowMissing: true])
                }
            }
        }

        stage('Kubernetes Deployment') {
            steps {
                sh '''
                    kubectl get nodes

                    # Put this build's number into the image names.
                    rm -rf k8s-ready && cp -r k8s k8s-ready
                    sed -i "s/BUILD_TAG/$BUILD_NUMBER/g" k8s-ready/*.yaml

                    kubectl apply -f k8s-ready/00-namespace.yaml
                    # Create a random database password, the first time only.
                    if ! kubectl -n mini-store get secret postgres-secret > /dev/null 2>&1; then
                        tr -d '\\n' < /proc/sys/kernel/random/uuid |
                            kubectl -n mini-store create secret generic postgres-secret --from-file=password=/dev/stdin
                    fi
                    kubectl apply -f k8s-ready/

                    for d in postgres product-service order-service frontend; do
                        kubectl -n mini-store rollout status deployment/$d --timeout=240s
                    done
                '''
                sh '''
                    kubectl get pv
                    kubectl -n mini-store get deployments,pods,services,pvc,hpa -o wide
                    curl -fsS --retry 10 --retry-delay 3 --retry-all-errors http://localhost:30080/health
                    curl -fsS http://localhost:30080/ | grep Laptop
                    curl -fsS http://localhost:30080/orders | grep "Latest orders"
                '''
            }
            post {
                failure {
                    sh '''
                        kubectl -n mini-store get pods || true
                        kubectl -n mini-store get events --sort-by=.lastTimestamp | tail -30 || true
                    '''
                }
            }
        }

        stage('Prometheus and Grafana') {
            steps {
                sh '''
                    # A new hash restarts the pods only when these files change.
                    hash=$(cat monitoring/* | sha1sum | cut -c1-12)
                    rm -rf monitoring-ready && mkdir monitoring-ready
                    cp monitoring/*.yaml monitoring-ready/
                    sed -i "s/CONFIG_HASH/$hash/g" monitoring-ready/*.yaml

                    kubectl apply -f monitoring-ready/00-namespace.yaml
                    kubectl -n monitoring create configmap prometheus-config \\
                        --from-file=monitoring/prometheus.yml --dry-run=client -o yaml | kubectl apply -f -
                    kubectl -n monitoring create configmap grafana-dashboards \\
                        --from-file=monitoring/grafana-dashboard.json --dry-run=client -o yaml | kubectl apply -f -
                    # Create a random Grafana password, the first time only.
                    if ! kubectl -n monitoring get secret grafana-secret > /dev/null 2>&1; then
                        tr -d '\\n' < /proc/sys/kernel/random/uuid |
                            kubectl -n monitoring create secret generic grafana-secret --from-file=password=/dev/stdin
                    fi
                    kubectl apply -f monitoring-ready/

                    for d in kube-state-metrics prometheus grafana; do
                        kubectl -n monitoring rollout status deployment/$d --timeout=300s
                    done
                    kubectl -n monitoring get pods,services
                    curl -fsS --retry 10 --retry-delay 3 --retry-all-errors http://localhost:30090/-/ready
                    curl -fsS --retry 10 --retry-delay 3 --retry-all-errors http://localhost:30300/api/health
                '''
            }
            post {
                failure {
                    sh '''
                        kubectl -n monitoring get pods || true
                        kubectl -n monitoring get events --sort-by=.lastTimestamp | tail -30 || true
                    '''
                }
            }
        }

        stage('Cleanup') {
            when { expression { params.RUN_CLEANUP != false } }
            steps {
                script {
                    def minutes = (params.CLEANUP_DELAY_MINUTES ?: '10').toInteger()
                    echo "Cleanup starts in ${minutes} minutes. Check the store and Grafana now."
                    sleep time: minutes, unit: 'MINUTES'
                }
                sh '''
                    echo "== Kubernetes: autoscalers, deployments, services and storage claim =="
                    kubectl -n mini-store delete hpa,deployments,services,pvc --all --timeout=180s
                    echo "== Kubernetes: Prometheus and Grafana =="
                    kubectl delete -f monitoring-ready/ --ignore-not-found --timeout=180s
                    echo "== Kubernetes: namespace and persistent volume =="
                    kubectl delete -f k8s-ready/ --ignore-not-found --timeout=180s
                    minikube ssh -- sudo rm -rf /data/mini-store-postgres
                    minikube image ls | grep mini-store | xargs -r -n1 minikube image rm || true
                '''
                sh '''
                    echo "== Docker: containers, volumes and images of the store =="
                    docker ps -aq --filter name=mini-store | xargs -r docker rm -f
                    docker volume ls -q --filter name=mini-store | xargs -r docker volume rm
                    docker images --format '{{.Repository}}:{{.Tag}}' | grep mini-store | xargs -r docker rmi -f
                    docker image prune -f
                '''
                sh '''
                    echo "== What is left =="
                    kubectl get namespaces
                    kubectl get pv
                    docker ps -a
                    docker images
                '''
            }
        }
    }

    post {
        success { echo 'Pipeline finished successfully.' }
        failure { echo 'Pipeline failed. The stages after the failure were skipped.' }
    }
}
