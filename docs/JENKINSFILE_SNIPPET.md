# Jenkins Pipeline Snippet (No-git)

Use this minimal snippet to run No-git in Jenkins. Assumes a Python environment is available.

```groovy
pipeline {
  agent any
  stages {
    stage('Checkout') {
      steps {
        checkout scm
      }
    }
    stage('Verify') {
      steps {
        sh 'python -m pip install -r requirements.txt'
        sh 'python -m nogit verify --state nogit_state.yaml'
      }
    }
    stage('CI Event') {
      steps {
        sh 'python -m nogit ci emit --out reports/ci/nogit_ci_event.json --state nogit_state.yaml || true'
        archiveArtifacts artifacts: 'reports/ci/**', onlyIfSuccessful: false
      }
    }
  }
  post {
    always {
      junit allowEmptyResults: true, testResults: '**/junit*.xml'
      archiveArtifacts artifacts: 'reports/**', onlyIfSuccessful: false
    }
  }
}
```
