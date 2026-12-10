// O(n), so sanh hai nhip lien tiep.
#include <bits/stdc++.h>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    int n, prev, cur, res = 0;
    cin >> n >> prev;
    for (int i = 1; i < n; ++i) {
        cin >> cur;
        res += cur != prev;
        prev = cur;
    }
    cout << res << '\n';
}
