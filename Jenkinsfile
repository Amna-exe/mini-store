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
    }

    post {
        success { echo 'Pipeline finished successfully.' }
        failure { echo 'Pipeline failed. The stages after the failure were skipped.' }
    }
}
