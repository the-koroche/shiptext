#pragma once
#include <cerrno>
#include <cstring>
#include <iostream>
#include <string>
#include <fcntl.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
class ControlSocket {
public:
    explicit ControlSocket(const std::string& path) : path_(path) {
        if (path_.empty()) return;

        listenFd_ = ::socket(AF_UNIX, SOCK_STREAM, 0);
        if (listenFd_ < 0) {
            std::cerr << "Warning: cannot create control socket\n";
            return;
        }

        int flags = fcntl(listenFd_, F_GETFL, 0);
        fcntl(listenFd_, F_SETFL, flags | O_NONBLOCK);

        sockaddr_un addr{};
        addr.sun_family = AF_UNIX;
        if (path_.size() >= sizeof(addr.sun_path)) {
            std::cerr << "Warning: socket path too long\n";
            close(listenFd_);
            listenFd_ = -1;
            return;
        }
        std::strncpy(addr.sun_path, path_.c_str(), sizeof(addr.sun_path) - 1);
        ::unlink(path_.c_str());

        if (bind(listenFd_, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) < 0 ||
            listen(listenFd_, 4) < 0) {
            std::cerr << "Warning: cannot bind/listen on control socket\n";
            close(listenFd_);
            listenFd_ = -1;
            return;
        }
        active_ = true;
    }

    ~ControlSocket() {
        if (clientFd_ >= 0) close(clientFd_);
        if (listenFd_ >= 0) close(listenFd_);
        if (!path_.empty()) ::unlink(path_.c_str());
    }

    // Non-blocking poll for newline-terminated commands
    bool poll(std::string& cmd) {
        if (!active_) return false;

        if (clientFd_ < 0) {
            int fd = accept(listenFd_, nullptr, nullptr);
            if (fd >= 0) {
                int flags = fcntl(fd, F_GETFL, 0);
                fcntl(fd, F_SETFL, flags | O_NONBLOCK);
                clientFd_ = fd;
                buf_.clear();
            }
        }
        if (clientFd_ < 0) return false;

        char tmp[256];
        ssize_t n = read(clientFd_, tmp, sizeof(tmp));
        if (n > 0) {
            buf_.append(tmp, n);
        } else if (n == 0 || (n < 0 && errno != EAGAIN && errno != EWOULDBLOCK)) {
            close(clientFd_);
            clientFd_ = -1;
            buf_.clear();
            return false;
        }

        auto pos = buf_.find('\n');
        if (pos == std::string::npos) return false;

        cmd = buf_.substr(0, pos);
        if (!cmd.empty() && cmd.back() == '\r') cmd.pop_back();
        buf_.erase(0, pos + 1);
        return true;
    }

    void reply(const std::string& msg) {
        if (clientFd_ < 0) return;
        std::string out = msg + "\n";
        (void)write(clientFd_, out.data(), out.size());
    }

private:
    std::string path_;
    int         listenFd_ = -1;
    int         clientFd_ = -1;
    std::string buf_;
    bool        active_ = false;
};

// ---------------------------------------------------------------------------
// ASCII Ship Sprites
// ---------------------------------------------------------------------------

