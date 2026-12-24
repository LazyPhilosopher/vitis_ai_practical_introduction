// A window with one button that switches the yellow LED.
#include "led.h"

#include <QApplication>
#include <QFont>
#include <QLabel>
#include <QPushButton>
#include <QVBoxLayout>
#include <QWidget>
#include <QThread>

#include <exception>
#include <iostream>

int main(int argc, char *argv[])
{
    QApplication app(argc, argv);
    app.setFont(QFont("Liberation Sans", 24));

    try {
        Led led("a0010000.gpio", 0);


        QWidget window;
        window.setWindowTitle("Ball balancer");

        QLabel text("The LED is off");
        text.setAlignment(Qt::AlignCenter);

        QPushButton button("LED");
        button.setMinimumHeight(200);

        QVBoxLayout layout(&window);
        layout.addWidget(&text);
        layout.addWidget(&button);

        // The event: when the button is clicked, run this piece of code
        QObject::connect(&button, &QPushButton::clicked, [&] {
            led.set(!led.isOn());
            text.setText(led.isOn() ? "The LED is on" : "The LED is off");
        });

        QObject::connect(&button, &QPushButton::clicked, [&] {
            QThread::sleep(2);      // pretend that we wait for a slow camera
            led.set(!led.isOn());
        });

        window.show();
        return app.exec();      // the event loop: waits here until the window closes
    } catch (const std::exception &e) {
        std::cerr << "Error: " << e.what() << std::endl;
        return 1;
    }
}

