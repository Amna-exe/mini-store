pipeline {
    agent any

    triggers { githubPush() }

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
    }

    post {
        success { echo 'Pipeline finished successfully.' }
        failure { echo 'Pipeline failed. The stages after the failure were skipped.' }
    }
}
