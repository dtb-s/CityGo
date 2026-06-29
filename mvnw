#!/bin/sh
# Maven Wrapper shell script

MAVEN_PROJECTBASEDIR=$(cd -P -- "$(dirname -- "$0")" && pwd -P)
MAVEN_OPTS="${MAVEN_OPTS:--Xmx1024m}"

export MAVEN_PROJECTBASEDIR

exec java $MAVEN_OPTS \
  -classpath "$MAVEN_PROJECTBASEDIR/.mvn/wrapper/maven-wrapper.jar" \
  -Dmaven.multiModuleProjectDirectory="$MAVEN_PROJECTBASEDIR" \
  org.apache.maven.wrapper.MavenWrapperMain \
  "$@"
