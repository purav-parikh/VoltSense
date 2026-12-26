#include <Arduino_RouterBridge.h>
#include "controller.h"

#if !defined(LED3_R) && defined(LEDR3)
#define LED3_R LEDR3
#endif
vs::State controller;
uint32_t lampStart;
bool testing=false;
int lampTest(int value) {
    lampStart=millis();
    testing=true;
    return value;
}
int echoInt(int value) { return value; }
String echoText(String value) { return value; }
String evaluate(String frame) {
    char reply[48];
    vs::evaluate(controller,frame.c_str(),millis(),reply);
    return String(reply);
}
void setup() {
    pinMode(LED3_R, OUTPUT);
    digitalWrite(LED3_R,HIGH);
    Bridge.begin();
    Bridge.provide_safe("lampTest",lampTest);
    Bridge.provide_safe("echoInt",echoInt);
    Bridge.provide_safe("echoText",echoText);
    Bridge.provide_safe("evaluate",evaluate);
}
void loop() {
    controller.tick(millis());
    if (testing && uint32_t(millis()-lampStart)>=750) testing=false;
    digitalWrite(LED3_R,(testing || controller.latch) ? LOW : HIGH);
}

