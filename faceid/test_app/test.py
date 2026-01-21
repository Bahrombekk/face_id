import cv2

url = "http://admin:1q2w3e4r5t@192.168.1.203:8080/video"
cap = cv2.VideoCapture(url)

while True:
    ret, frame = cap.read()
    if not ret:
        print("Frame olinmadi!")
        break

    cv2.imshow("Phone Camera", frame)

    if cv2.waitKey(1) == 27: # ESC
        break

cap.release()
cv2.destroyAllWindows()
