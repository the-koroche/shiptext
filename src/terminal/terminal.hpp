#pragma once
#include <iostream>
#include <sys/ioctl.h>
#include <termios.h>
#include <unistd.h>
class Terminal {
public:
    Terminal(bool useAltScreen, bool screensaverMode, bool blockMode)
        : useAlt_(useAltScreen), screensaver_(screensaverMode), block_(blockMode) {
        if (tcgetattr(STDIN_FILENO, &oldTerm_) == 0) {
            termios newt = oldTerm_;
            newt.c_lflag &= ~(ICANON | ECHO); // Non-blocking raw key reads
            newt.c_cc[VMIN]  = 0;
            newt.c_cc[VTIME] = 0;
            if (block_) {
                newt.c_lflag &= ~ISIG; // Disable Ctrl+C / Ctrl+\ terminal signals
            }
            tcsetattr(STDIN_FILENO, TCSANOW, &newt);
            configured_ = true;
        }

        std::cout << "\033[?25l" << std::flush; // Hide cursor

        if (useAlt_) {
            std::cout << "\033[?1049h\033[2J\033[H" << std::flush; // Switch to alt screen
        }
    }

    ~Terminal() {
        std::cout << "\033[0m\033[?25h" << std::flush; // Restore cursor & styles
        if (useAlt_) {
            std::cout << "\033[?1049l" << std::flush; // Return to main screen
        }
        if (configured_) {
            tcsetattr(STDIN_FILENO, TCSANOW, &oldTerm_);
        }
    }

    // Query live terminal dimensions
    void size(int& width, int& height) const {
        winsize ws{};
        if (ioctl(STDOUT_FILENO, TIOCGWINSZ, &ws) == 0 &&
            ws.ws_col > 0 && ws.ws_row > 0) {
            width  = ws.ws_col;
            height = ws.ws_row;
            return;
        }
        width  = 80;
        height = 24;
    }

    // Check keyboard input for quit triggers
    bool shouldQuit() const {
        if (block_) return false; // Never quit on user input in block mode

        char ch;
        if (read(STDIN_FILENO, &ch, 1) > 0) {
            if (screensaver_) return true; // Any key exits screensaver
            return ch == 'q' || ch == 'Q' || ch == 27;
        }
        return false;
    }

private:
    termios oldTerm_{};
    bool    configured_  = false;
    bool    useAlt_      = true;
    bool    screensaver_ = false;
    bool    block_       = false;
};

// ---------------------------------------------------------------------------
// Unix Domain Control Socket
// ---------------------------------------------------------------------------

