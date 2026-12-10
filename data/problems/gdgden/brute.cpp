// O(n), gom cac doan cung mau.
#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> a(n);
    for (int &x : a) cin >> x;
    a.erase(unique(a.begin(), a.end()), a.end());
    cout << a.size() - 1 << '\n';
}
