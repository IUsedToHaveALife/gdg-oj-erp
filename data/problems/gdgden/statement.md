## Đề bài

Ở sân khấu ngày hội GDG, bảng điều khiển ghi lại màu đèn ở ~n~ nhịp liên tiếp. Màu ở nhịp thứ ~i~ có mã số ~a_i~. Kỹ thuật viên cần đếm số lần đèn đổi màu giữa hai nhịp liên tiếp.

Nhịp đầu tiên chỉ cho biết màu ban đầu. Nếu bảng chỉ ghi một nhịp, số lần đổi màu bằng ~0~.

## Dữ liệu vào

- Dòng đầu chứa số nguyên ~n~.
- Dòng thứ hai chứa ~n~ số nguyên ~a_1, a_2, \ldots, a_n~ theo thứ tự các nhịp.

## Dữ liệu ra

In một số nguyên là số lần đèn đổi màu giữa hai nhịp liên tiếp.

## Ràng buộc

- ~1 \le n \le 100000~.
- ~0 \le a_i \le 10^9~.

## Subtask

| Subtask | Điểm | Ràng buộc |
| --- | --- | --- |
| 1 | 20 | ~1 \le n \le 10~ |
| 2 | 30 | ~1 \le n \le 1000~ |
| 3 | 50 | ~1 \le n \le 100000~ |

## Ví dụ

### Input

```
6
4 4 2 2 4 1
```

### Output

```
3
```

## Giải thích

Đèn đổi màu ở nhịp thứ ba, thứ năm và thứ sáu.
