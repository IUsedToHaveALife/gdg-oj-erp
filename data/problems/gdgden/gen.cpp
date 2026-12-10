// O(n).
#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    if (argc != 4) return 1;
    int n = stoi(argv[1]);
    string mode = argv[2];
    mt19937 rng(stoul(argv[3]));
    cout << n << '\n';
    int color = 0;
    for (int i = 0; i < n; ++i) {
        if (mode == "alternate") color = (i % 2) * 1000000000;
        if (mode == "last") color = i == n - 1;
        if (mode == "random" && rng() % 3 == 0) color = rng() % 9;
        cout << color << (i + 1 == n ? '\n' : ' ');
    }
}
