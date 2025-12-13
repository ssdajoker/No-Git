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
        sh 'python -m nogit audit --giga --strict --json --state nogit_state.yaml'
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

## Gauntlet (tiered) pipeline

```groovy
// Jenkinsfile (snippet)
// Assumes python + git available on agent
pipeline {
  agent any
  options { timestamps() }

  environment {
    PYTHONUNBUFFERED = "1"
    NOGIT_MOMMY = "0"
  }

  stages {
    stage('Checkout') {
      steps {
        checkout scm
        sh 'git fetch --tags --force || true'
      }
    }

    stage('Setup') {
      steps {
        sh '''
          set -e
          python3 -V
          python3 -m pip install --upgrade pip
          python3 -m pip install -e .
          python3 -m pip install pytest pyyaml
        '''
      }
    }

    stage('Gauntlet') {
      steps {
        script {
          def ref = sh(script: "git describe --tags --exact-match 2>/dev/null || true", returnStdout: true).trim()
          def isTag = ref.startsWith("v")
          def isPR = env.CHANGE_ID != null

          // PR: 0-1, main: 0-3, tag: 0-5
          def maxTier = isTag ? 5 : (isPR ? 1 : 3)

          for (int t = 0; t <= maxTier; t++) {
            sh "python3 -m nogit gauntlet --tier ${t} --seal"
          }
        }
      }
    }
  }

  post {
    always {
      archiveArtifacts artifacts: 'reports/**, dist/**, .nogit_cache.json', allowEmptyArchive: true
      junit allowEmptyResults: true, testResults: '**/junit*.xml'
    }
  }
}
```
